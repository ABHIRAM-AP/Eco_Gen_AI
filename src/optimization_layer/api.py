"""
Layer 3 Optimization API — EcoGen-AI.

Standalone FastAPI app exposing the predictor (latency/energy) and the
carbon forecaster (24-hour gCO2/kWh per region) as HTTP endpoints.

Read-only: never writes to ecogen.db and never edits Layer 1 / Layer 2 code.
Model artifacts live in src/optimization_layer/models/ (gitignored).

Run standalone:
    uv run uvicorn src.optimization_layer.api:app --reload --port 8003

Mount later (requires editing main.py — not done here):
    from src.optimization_layer.api import app as optimization_app
    root_app.mount("/optimize", optimization_app)
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .forecaster.forecaster import DEFAULT_CARBON_CSV, forecast, greenest_hour, load_carbon
from .predictor.features import build_feature_frame, compute_tokens_out_avg, load_events, split_by_time
from .predictor.predictor import train
from .router.router import RouterRequest, RouterResponse, route as route_job

app = FastAPI(
    title="EcoGen-AI Layer 3 Optimization",
    description=(
        "ML optimization layer: latency/energy prediction and 24-hour "
        "carbon-intensity forecasting per region."
    ),
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent  # src/optimization_layer
MODELS_DIR = BASE_DIR / "models"
DEFAULT_MODEL_PATH = MODELS_DIR / "predictor.joblib"

# api.py is at src/optimization_layer/api.py -> parents[2] reaches repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVENTS_CSV = (
    REPO_ROOT
    / "Synthetic_Data_Generator "
    / "out_full"
    / "events.csv"
)

_NUMERIC_FEATURES = [
    "tokens_in",
    "tokens_out_avg",
    "param_count_b",
    "active_param_count_b",
    "num_gpus_used",
    "batch_size",
]


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------
class PredictRequest(BaseModel):
    model_name: str = Field(..., description="Model name, e.g. gemini-2.0-flash")
    task_type: str = Field(..., description="Task type, e.g. chat")
    tokens_in: int = Field(..., ge=0)
    tokens_out: int | None = Field(None, ge=0, description="If omitted, estimated from training-data average")
    pue: float = Field(1.2, ge=1.0)
    num_gpus_used: int = Field(1, ge=1)
    param_count_b: float | None = Field(None, ge=0)
    active_param_count_b: float | None = Field(None, ge=0)
    gpu_model: str | None = Field(None)
    batch_size: int = Field(1, ge=1)
    region: str | None = Field(None)


class PredictResponse(BaseModel):
    latency_sec: float
    energy_Wh: float
    model_family: str


class TrainPredictorRequest(BaseModel):
    events_csv_path: str = Field(..., description="Path to events CSV")
    model_path: str = Field(str(DEFAULT_MODEL_PATH), description="Output joblib path")


class TrainPredictorResponse(BaseModel):
    model_path: str
    family: str
    results: dict


class ForecastResponse(BaseModel):
    region: str
    hours: int
    forecast: list[dict]


class GreenestHourResponse(BaseModel):
    region: str
    timestamp: str
    predicted_carbon_intensity_gco2_per_kwh: float


class CurrentCarbonResponse(BaseModel):
    region: str
    carbon_intensity_gco2_per_kwh: float
    source: str


# ---------------------------------------------------------------------------
# Predictor helpers
# ---------------------------------------------------------------------------
def _load_payload() -> dict:
    """Load the saved predictor joblib payload."""
    if not DEFAULT_MODEL_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="Predictor model not trained yet. POST /train-predictor first.",
        )
    return joblib.load(DEFAULT_MODEL_PATH)


def _build_predict_row(req: PredictRequest, payload: dict) -> pd.DataFrame:
    """Build a single-row feature frame aligned to training columns.

    Mirrors predictor/features.build_feature_frame exactly: numeric features
    plus one-hot dummies for model, task, gpu, and region (drop_first=True),
    then reindexed to the training column order with missing columns filled 0.
    """
    x_columns = payload["x_columns"]
    tokens_out_avg_map = payload["tokens_out_avg_map"]
    global_mean = payload["tokens_out_global_mean"]

    key = (req.model_name, req.task_type)
    tokens_out_avg = float(tokens_out_avg_map.get(key, global_mean))

    df = pd.DataFrame(
        {
            "tokens_in": [float(req.tokens_in)],
            "tokens_out_avg": [tokens_out_avg],
            "param_count_b": [
                float(req.param_count_b) if req.param_count_b is not None else 0.0
            ],
            "active_param_count_b": [
                float(req.active_param_count_b)
                if req.active_param_count_b is not None
                else 0.0
            ],
            "num_gpus_used": [float(req.num_gpus_used)],
            "batch_size": [float(req.batch_size)],
            "model_name": [req.model_name],
            "task_type": [req.task_type],
            "gpu_model": [req.gpu_model if req.gpu_model else "Unknown"],
            "region": [req.region if req.region else "Unknown"],
        }
    )

    X = df[_NUMERIC_FEATURES].copy()
    for col, prefix in [
        ("model_name", "model"),
        ("task_type", "task"),
        ("gpu_model", "gpu"),
        ("region", "region"),
    ]:
        dummies = pd.get_dummies(df[col], prefix=prefix)
        X = pd.concat([X, dummies], axis=1)

    # Align to training columns; fill any missing dummy column with 0.
    for col in x_columns:
        if col not in X.columns:
            X[col] = 0.0
    return X[x_columns]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/health", tags=["Health"])
def health():
    return {
        "service": "EcoGen-AI Layer 3 Optimization",
        "layer": 3,
        "status": "operational",
        "capabilities": [
            "forecast_next_24h_carbon_per_region",
            "greenest_hour_per_region",
            "current_carbon_intensity_per_region",
            "predict_latency_and_energy",
            "train_predictor",
        ],
    }


@app.get("/forecast/{region}", response_model=ForecastResponse, tags=["Carbon Forecaster"])
def forecast_endpoint(region: str, hours: int = 24):
    """Predict hourly gCO2/kWh for the next ``hours`` hours for ``region``."""
    try:
        fc = forecast(region, hours=hours, carbon_path=DEFAULT_CARBON_CSV)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {
        "region": region,
        "hours": hours,
        "forecast": [
            {
                "timestamp": str(row["timestamp"]),
                "predicted_carbon_intensity_gco2_per_kwh": float(row["predicted_carbon_intensity_gco2_per_kwh"]),
            }
            for _, row in fc.iterrows()
        ],
    }


@app.get("/greenest-hour/{region}", response_model=GreenestHourResponse, tags=["Carbon Forecaster"])
def greenest_hour_endpoint(region: str, hours: int = 24):
    """Return the forecast hour with the lowest predicted carbon intensity."""
    try:
        gh = greenest_hour(region, hours=hours, carbon_path=DEFAULT_CARBON_CSV)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {
        "region": region,
        "timestamp": str(gh["timestamp"]),
        "predicted_carbon_intensity_gco2_per_kwh": float(gh["predicted_carbon_intensity_gco2_per_kwh"]),
    }


@app.get("/current-carbon/{region}", response_model=CurrentCarbonResponse, tags=["Carbon Forecaster"])
def current_carbon_endpoint(region: str):
    """Latest available carbon intensity for ``region`` (read-only, synthetic series)."""
    df = load_carbon(DEFAULT_CARBON_CSV)
    region_df = df[df["region"] == region].sort_values("timestamp")
    if region_df.empty:
        raise HTTPException(status_code=404, detail=f"No carbon data for region: {region}")
    latest = region_df.iloc[-1]
    return {
        "region": region,
        "carbon_intensity_gco2_per_kwh": float(latest["carbon_intensity_gco2_per_kwh"]),
        "source": "carbon_series.csv (latest available)",
    }


@app.post("/train-predictor", response_model=TrainPredictorResponse, tags=["Predictor"])
def train_predictor(req: TrainPredictorRequest):
    """Train the latency/energy predictor from an events CSV and save it."""
    events_path = Path(req.events_csv_path)
    if not events_path.exists():
        raise HTTPException(status_code=404, detail=f"Events CSV not found: {events_path}")

    df = load_events(str(events_path))
    train_df, test_df = split_by_time(df)

    lookup = compute_tokens_out_avg(train_df)
    avg_series = train_df.groupby(["model_name", "task_type"])["tokens_out"].mean()
    tokens_out_avg_map = {(m, t): float(v) for (m, t), v in avg_series.items()}
    global_mean = float(train_df["tokens_out"].mean())

    X_train, y_lat_train, y_en_train, dummy_columns = build_feature_frame(train_df, lookup)
    X_test, y_lat_test, y_en_test, _ = build_feature_frame(test_df, lookup, dummy_columns)

    model_path = Path(req.model_path)
    results, family = train(
        X_train, X_test, y_lat_train, y_lat_test, y_en_train, y_en_test, model_path
    )

    # Rewrite the saved payload to include prediction metadata.
    payload = joblib.load(model_path)
    payload.update(
        {
            "numeric_cols": _NUMERIC_FEATURES,
            "region_cols": sorted(train_df["region"].unique().tolist()),
            "x_columns": list(X_train.columns),
            "tokens_out_avg_map": tokens_out_avg_map,
            "tokens_out_global_mean": global_mean,
        }
    )
    joblib.dump(payload, model_path)

    return {
        "model_path": str(model_path),
        "family": family,
        "results": {
            fam: {t: {"mae": round(v["mae"], 4), "r2": round(v["r2"], 4)} for t, v in res.items()}
            for fam, res in results.items()
        },
    }


@app.post("/route", response_model=RouterResponse, tags=["Router"])
def route_endpoint(req: RouterRequest):
    """Recommend a (model, region, time) route for an inference job."""
    return route_job(req)


@app.post("/predict", response_model=PredictResponse, tags=["Predictor"])
def predict(req: PredictRequest):
    """Predict latency_sec and energy_Wh for a hypothetical event."""
    payload = _load_payload()
    latency_model = payload["latency_model"]
    energy_model = payload["energy_model"]
    family = payload["family"]

    X = _build_predict_row(req, payload)
    latency = float(latency_model.predict(X)[0])
    energy = float(energy_model.predict(X)[0])

    return PredictResponse(
        latency_sec=round(latency, 4),
        energy_Wh=round(energy, 4),
        model_family=family,
    )
