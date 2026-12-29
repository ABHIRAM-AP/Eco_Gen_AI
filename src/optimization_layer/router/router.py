"""
Router for Layer 3: picks a (model, region, time) route for an inference job.

Rules only — never trains or calls a model. Energy/latency come from the
trained predictor (api._build_predict_row reuses the existing feature logic);
carbon comes from the forecaster (one forecast per region, cached per request).
Policy row_filters prune models/regions/task types. Max latency is a hard
filter; urgent jobs take the first forecast hour, deferrable jobs take the
greenest hour before the deadline. Falls back to the default when nothing
qualifies.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import joblib
from pydantic import BaseModel, Field

from ..forecaster.forecaster import forecast
from ...policy_filter.policy import load_policy

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent          # .../optimization_layer/router
MODELS_DIR = BASE_DIR.parent / "models"
DEFAULT_MODEL_PATH = MODELS_DIR / "predictor.joblib"

# ---------------------------------------------------------------------------
# Model catalogue (mirrors Synthetic_Data_Generator /config.py MODELS)
# name -> (param_count_b, active_param_count_b). GPU assumed T4 with
# num_gpus_used=1 (the config's tokens_per_sec_ref is on the T4 baseline).
# ---------------------------------------------------------------------------
MODELS: dict[str, tuple[float, float]] = {
    "gemini-2.0-flash": (30.0, 30.0),
    "llama3.2:3b": (3.0, 3.0),
    "mistral:7b": (7.0, 7.0),
    "llama3.1:8b": (8.0, 8.0),
    "mixtral:8x7b": (47.0, 13.0),
}

# name -> pue (mirrors Synthetic_Data_Generator /config.py REGIONS)
REGIONS: dict[str, float] = {
    "UK": 1.15,
    "India": 1.40,
    "Germany": 1.25,
    "US-West": 1.10,
    "Norway": 1.05,
}

DEFAULT_MODEL = "gemini-2.0-flash"
DEFAULT_REGION = "UK"
_HEAVY_TASKS = {"code", "reasoning"}
_TOKENS_THRESHOLD = 2000
_FORECAST_HOURS = 24


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class RouterRequest(BaseModel):
    model_name: str | None = Field(None, description="Preferred model; may be overridden by policy")
    task_type: str = Field("chat", description="Task type, e.g. chat, code, reasoning")
    tokens_in: int = Field(0, ge=0)
    max_latency_sec: float | None = Field(None, ge=0, description="Hard cap on predicted latency")
    deadline_hours: int | None = Field(None, ge=1, description="Deadline in forecast hours (deferrable jobs)")
    urgent: bool = Field(False, description="Use the first forecast hour regardless of carbon")
    region: str | None = Field(None, description="Preferred region; may be overridden by policy")
    policy_name: str = Field("default", description="Policy profile supplying row filters")


class RouterResponse(BaseModel):
    model: str
    region: str
    time: str
    latency_sec: float
    energy_Wh: float
    co2_g: float
    saving_vs_default_g: float
    reason: str


# ---------------------------------------------------------------------------
# Capability filter (rule, not ML)
# ---------------------------------------------------------------------------
def capable_models(task_type: str, tokens_in: int) -> list[str]:
    """Models eligible for this job. Heavy tasks (code/reasoning) or
    tokens_in > 2000 require active params >= 13B (an assumption)."""
    heavy = task_type in _HEAVY_TASKS or tokens_in > _TOKENS_THRESHOLD
    return [
        name for name, (params, active) in MODELS.items()
        if not heavy or active >= 13
    ]


# ---------------------------------------------------------------------------
# Predictor wrapper (reuses api's feature-building logic)
# ---------------------------------------------------------------------------
def _load_payload() -> dict:
    if not DEFAULT_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Predictor model not found at {DEFAULT_MODEL_PATH}. "
            "Train it first (POST /train-predictor)."
        )
    payload = joblib.load(DEFAULT_MODEL_PATH)
    if "x_columns" not in payload:
        raise ValueError(
            "Saved predictor lacks training metadata (x_columns). "
            "Retrain via POST /train-predictor so the payload is complete."
        )
    return payload


def _predict(model_name, region, task_type, tokens_in, payload, pue=1.2):
    """Predict (latency_sec, energy_Wh) for one (model, region) pair.

    Reuses api._build_predict_row, which builds a single-row feature frame
    aligned to the training columns (numeric features plus one-hot dummies for
    model/task/gpu/region, reindexed with 0-fill). Passes param counts, GPU
    count (1 x T4) and region so energy reflects the region's PUE.
    """
    params, active = MODELS[model_name]
    req = SimpleNamespace(
        model_name=model_name,
        task_type=task_type,
        tokens_in=tokens_in,
        tokens_out=None,
        pue=pue,
        num_gpus_used=1,
        param_count_b=params,
        active_param_count_b=active,
        gpu_model="T4",
        batch_size=1,
        region=region,
    )
    from ..api import _build_predict_row  # lazy import to avoid circular import

    X = _build_predict_row(req, payload)
    latency = float(payload["latency_model"].predict(X)[0])
    energy = float(payload["energy_model"].predict(X)[0])
    return latency, energy


# ---------------------------------------------------------------------------
# Carbon (cached once per region per request)
# ---------------------------------------------------------------------------
def _carbon(region, carbon_cache):
    if region not in carbon_cache:
        carbon_cache[region] = forecast(region, hours=_FORECAST_HOURS)
    return carbon_cache[region]


# ---------------------------------------------------------------------------
# Policy helpers
# ---------------------------------------------------------------------------
def _task_allowed(task_type, policy) -> bool:
    rf = policy.row_filters
    if rf.task_types and task_type not in rf.task_types:
        return False
    if task_type in rf.exclude_task_types:
        return False
    return True


def _default_route(payload, carbon_cache, task_type, tokens_in):
    """Fallback: default model/region at the first forecast hour."""
    model, region = DEFAULT_MODEL, DEFAULT_REGION
    latency, energy = _predict(model, region, task_type, tokens_in, payload,
                               pue=REGIONS.get(region, 1.2))
    fc = _carbon(region, carbon_cache)
    row = fc.iloc[0]
    intensity = float(row["predicted_carbon_intensity_gco2_per_kwh"])
    co2_g = energy / 1000.0 * intensity
    return RouterResponse(
        model=model, region=region, time=str(row["timestamp"]),
        latency_sec=round(latency, 4), energy_Wh=round(energy, 4),
        co2_g=round(co2_g, 4), saving_vs_default_g=0.0,
        reason="no candidate qualified; fell back to default",
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def route(request: RouterRequest) -> RouterResponse:
    payload = _load_payload()
    policy = load_policy(request.policy_name)
    carbon_cache: dict = {}

    if not _task_allowed(request.task_type, policy):
        return _default_route(payload, carbon_cache, request.task_type, request.tokens_in)

    rf = policy.row_filters
    include_models = set(rf.models) if rf.models else None
    exclude_models = set(rf.exclude_models)
    exclude_regions = set(rf.exclude_regions)

    if include_models:
        model_candidates = [m for m in include_models if m in MODELS]
    elif request.model_name and request.model_name in MODELS:
        model_candidates = [request.model_name]
    else:
        model_candidates = list(MODELS)

    if rf.regions:
        region_universe = list(rf.regions)
    elif request.region:
        region_universe = [request.region]
    else:
        region_universe = list(REGIONS)

    best = None  # (co2_g, info dict)
    for model in model_candidates:
        if model in exclude_models:
            continue
        if model not in capable_models(request.task_type, request.tokens_in):
            continue
        for region in region_universe:
            if region in exclude_regions:
                continue
            pue = REGIONS.get(region, 1.2)
            try:
                latency, energy = _predict(model, region, request.task_type,
                                           request.tokens_in, payload, pue=pue)
            except KeyError:
                continue
            if request.max_latency_sec is not None and latency > request.max_latency_sec:
                continue
            try:
                fc = _carbon(region, carbon_cache)
            except ValueError:
                continue  # no carbon data for this region
            if request.urgent:
                row = fc.iloc[0]
            else:
                window = fc.iloc[: request.deadline_hours] if request.deadline_hours else fc
                row = window.loc[window["predicted_carbon_intensity_gco2_per_kwh"].idxmin()]
            intensity = float(row["predicted_carbon_intensity_gco2_per_kwh"])
            co2_g = energy / 1000.0 * intensity
            if best is None or co2_g < best[0]:
                best = (co2_g, {
                    "model": model, "region": region,
                    "time": str(row["timestamp"]),
                    "latency": latency, "energy": energy, "co2_g": co2_g,
                })

    if best is None:
        return _default_route(payload, carbon_cache, request.task_type, request.tokens_in)

    chosen = best[1]

    # Default route for the saving comparison.
    d_lat, d_en = _predict(DEFAULT_MODEL, DEFAULT_REGION, request.task_type,
                           request.tokens_in, payload, pue=REGIONS.get(DEFAULT_REGION, 1.2))
    d_fc = _carbon(DEFAULT_REGION, carbon_cache)
    d_row = d_fc.iloc[0]
    d_co2 = d_en / 1000.0 * float(d_row["predicted_carbon_intensity_gco2_per_kwh"])

    if chosen["model"] == DEFAULT_MODEL and chosen["region"] == DEFAULT_REGION:
        reason = "default was the lowest-carbon qualifying option"
    else:
        reason = "lowest carbon among qualifying candidates"

    return RouterResponse(
        model=chosen["model"], region=chosen["region"], time=chosen["time"],
        latency_sec=round(chosen["latency"], 4),
        energy_Wh=round(chosen["energy"], 4),
        co2_g=round(chosen["co2_g"], 4),
        saving_vs_default_g=round(d_co2 - chosen["co2_g"], 4),
        reason=reason,
    )