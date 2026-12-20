"""
Router decision logic.

Given a prompt, department, candidate regions, and a company/policy id:
1. load policy constraints
2. classify complexity
3. enumerate (model, region) candidates allowed by policy
4. predict runtime + energy per candidate
5. forecast carbon intensity for the candidate's region
6. compute gCO2e and cost per option
7. choose lowest-carbon option within quality constraints
8. return decision + explanation + alternatives + estimated savings vs default

Models/regions excluded by policy are never chosen. Complex prompts never
fall below the configured min model size.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import pandas as pd

from ..classifier.infer import load_final as load_classifier
from ..predictor.infer import load_predictor
from ..forecaster.infer import load_forecaster
from ..common.data import load_carbon_series
from .policy import RoutingPolicy, load_routing_policy

# Static model metadata from the synthetic generator config.
MODEL_PARAMS_B = {
    "gemini-2.0-flash": 30.0,
    "llama3.1:8b": 8.0,
    "mistral:7b": 7.0,
    "mixtral:8x7b": 47.0,
    "llama3.2:3b": 3.0,
}

MODEL_ACTIVE_PARAMS_B = {
    "gemini-2.0-flash": 30.0,
    "llama3.1:8b": 8.0,
    "mistral:7b": 7.0,
    "mixtral:8x7b": 13.0,
    "llama3.2:3b": 3.0,
}

DEFAULT_CANDIDATE_REGIONS = ["UK", "India", "Germany", "US-West", "Norway"]

# Default model/region used as the "before" baseline for savings estimates.
DEFAULT_MODEL = "gemini-2.0-flash"
DEFAULT_REGION = "US-West"

# Model -> provider mapping (matches generator config).
PROVIDER_BY_MODEL = {
    "gemini-2.0-flash": "gemini",
    "llama3.1:8b": "ollama",
    "mistral:7b": "ollama",
    "mixtral:8x7b": "ollama",
    "llama3.2:3b": "ollama",
}


@dataclass
class RouteRequest:
    prompt: str
    department: str = "Engineering"
    candidate_regions: list[str] = field(default_factory=lambda: list(DEFAULT_CANDIDATE_REGIONS))
    company_id: str = "default"
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    task_type: str = "chat"
    timestamp: Optional[pd.Timestamp] = None


@dataclass
class Option:
    model_name: str
    region: str
    runtime_sec: float
    energy_kwh: float
    carbon_intensity: float
    carbon_gco2eq: float
    cost_usd: float
    eligible: bool = True
    reason: str = ""


@dataclass
class RouteDecision:
    chosen: Option
    alternatives: list[Option]
    complexity: str
    policy_name: str
    explanation: str
    savings_vs_default: dict
    cache_hit: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "chosen": {
                "model_name": self.chosen.model_name,
                "region": self.chosen.region,
                "runtime_sec": self.chosen.runtime_sec,
                "energy_kwh": self.chosen.energy_kwh,
                "carbon_gco2eq": self.chosen.carbon_gco2eq,
                "cost_usd": self.chosen.cost_usd,
            },
            "alternatives": [
                {
                    "model_name": a.model_name,
                    "region": a.region,
                    "carbon_gco2eq": a.carbon_gco2eq,
                    "cost_usd": a.cost_usd,
                    "runtime_sec": a.runtime_sec,
                    "eligible": a.eligible,
                    "reason": a.reason,
                }
                for a in self.alternatives
            ],
            "complexity": self.complexity,
            "policy_name": self.policy_name,
            "explanation": self.explanation,
            "savings_vs_default": self.savings_vs_default,
            "cache_hit": self.cache_hit,
        }


def _parse_ts(ts: Optional[pd.Timestamp]) -> pd.Timestamp:
    if ts is None:
        return pd.Timestamp.now(tz="UTC")
    return pd.Timestamp(ts)


def _predict_option(
    predictor,
    model_name: str,
    region: str,
    tokens_in: int,
    tokens_out: int,
    gpu_model: str,
    num_gpus_used: int,
    batch_size: int,
    ts: pd.Timestamp,
) -> tuple[float, float]:
    X = pd.DataFrame(
        [
            {
                "model_name": model_name,
                "gpu_model": gpu_model,
                "num_gpus_used": num_gpus_used,
                "batch_size": batch_size,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "region": region,
                "timestamp": ts,
            }
        ]
    )
    out = predictor.predict(X)
    return float(out["runtime_sec"].iloc[0]), float(out["energy_kwh"].iloc[0])


def _representativeness_carbon(
    carbon: pd.DataFrame,
    region: str,
    ts: pd.Timestamp,
    forecaster=None,
    horizon: int = 1,
) -> float:
    """Representative carbon intensity for a region at/around ts.

    Uses the forecast when available for the horizon, else the nearest actual.
    """
    if forecaster is not None:
        try:
            preds = forecaster.predict(carbon, horizon=horizon, as_of=ts)
            if region in preds.index:
                return float(preds[region])
        except Exception:
            pass
    # Fallback: nearest actual timestamp for the region
    g = carbon[carbon["region"] == region].sort_values("timestamp")
    if g.empty:
        return float("nan")
    target = ts.floor("h")
    before = g[g["timestamp"] <= target]
    if len(before):
        return float(before.iloc[-1]["carbon_intensity_gco2_per_kwh"])
    after = g[g["timestamp"] >= target]
    if len(after):
        return float(after.iloc[0]["carbon_intensity_gco2_per_kwh"])
    return float(g.iloc[0]["carbon_intensity_gco2_per_kwh"])


def route(request: RouteRequest) -> RouteDecision:
    """Route a single request. Returns a RouteDecision."""
    policy = load_routing_policy(request.company_id)
    ts = _parse_ts(request.timestamp)
    carbon = load_carbon_series()
    forecaster = load_forecaster()

    # Classifier
    classifier = load_classifier()
    X_cls = pd.DataFrame(
        [{"prompt": request.prompt, "task_type": request.task_type}]
    )
    complexity = str(classifier.predict(X_cls)[0])

    # Tokens
    if request.tokens_in is None or request.tokens_out is None:
        # Estimate from prompt length when not provided
        base = max(1, len(request.prompt.split()))
        tokens_in = request.tokens_in or int(base * 1.2)
        tokens_out = request.tokens_out or int(base * 2.5)
    else:
        tokens_in = request.tokens_in
        tokens_out = request.tokens_out

    predictor = load_predictor()

    # Build candidate options
    candidates: list[Option] = []
    provider_by_model = {
        "gemini-2.0-flash": "gemini",
        "llama3.1:8b": "ollama",
        "mistral:7b": "ollama",
        "mixtral:8x7b": "ollama",
        "llama3.2:3b": "ollama",
    }

    # Department allow/deny
    if not policy.department_allowed(request.department):
        raise ValueError(
            f"Department '{request.department}' not allowed under policy '{policy.name}'."
        )

    eligible_regions = [
        r for r in request.candidate_regions if policy.region_allowed(r)
    ]
    eligible_models = [
        m
        for m in MODEL_PARAMS_B
        if policy.model_allowed(m, provider_by_model[m])
    ]

    # Quality constraint: complex prompts must not drop below min model size
    if complexity == "complex":
        eligible_models = [
            m for m in eligible_models if MODEL_PARAMS_B[m] >= policy.min_params_b_complex
        ]

    gpu_by_model = {
        "gemini-2.0-flash": "H100",
        "mixtral:8x7b": "A100",
        "llama3.1:8b": "RTX4090",
        "mistral:7b": "RTX4090",
        "llama3.2:3b": "T4",
    }
    gpus_by_model = {
        "gemini-2.0-flash": 1,
        "mixtral:8x7b": 1,
        "llama3.1:8b": 1,
        "mistral:7b": 1,
        "llama3.2:3b": 1,
    }

    for model_name in eligible_models:
        for region in eligible_regions:
            runtime, energy = _predict_option(
                predictor,
                model_name,
                region,
                tokens_in,
                tokens_out,
                gpu_by_model.get(model_name, "T4"),
                gpus_by_model.get(model_name, 1),
                1,
                ts,
            )
            ci = _representativeness_carbon(
                carbon, region, ts, forecaster=forecaster, horizon=1
            )
            # Layer 2: operational carbon = energy_kwh * carbon_intensity
            carbon_gco2eq = energy * ci
            # Cost: use model cost per token (gemini) or GPU-hour (ollama)
            cost = _estimate_cost(model_name, tokens_in, tokens_out, runtime)

            reasons = []
            if policy.max_latency_sec is not None and runtime > policy.max_latency_sec:
                reasons.append(f"latency {runtime:.2f}s > max {policy.max_latency_sec}s")
            if policy.max_cost_usd is not None and cost > policy.max_cost_usd:
                reasons.append(f"cost ${cost:.4f} > max ${policy.max_cost_usd}")
            if policy.max_carbon_gco2eq is not None and carbon_gco2eq > policy.max_carbon_gco2eq:
                reasons.append(
                    f"carbon {carbon_gco2eq:.3f} > max {policy.max_carbon_gco2eq}"
                )

            candidates.append(
                Option(
                    model_name=model_name,
                    region=region,
                    runtime_sec=runtime,
                    energy_kwh=energy,
                    carbon_intensity=ci,
                    carbon_gco2eq=carbon_gco2eq,
                    cost_usd=cost,
                    eligible=len(reasons) == 0,
                    reason="; ".join(reasons) if reasons else "eligible",
                )
            )

    if not candidates:
        raise ValueError(
            "No eligible routing candidates under policy "
            f"'{policy.name}'. Check excluded models/regions and constraints."
        )

    # Choose lowest-carbon eligible option; tie-break by cost then runtime
    eligible_options = [o for o in candidates if o.eligible]
    chosen = min(
        eligible_options,
        key=lambda o: (o.carbon_gco2eq, o.cost_usd, o.runtime_sec),
    )

    # Alternatives: eligible options that are not chosen, ranked by carbon
    alternatives = sorted(
        [o for o in eligible_options if o is not chosen],
        key=lambda o: (o.carbon_gco2eq, o.cost_usd),
    )[:3]

    # Savings vs default (default model/region)
    default_opt = next(
        (o for o in candidates if o.model_name == DEFAULT_MODEL and o.region == DEFAULT_REGION),
        None,
    )
    if default_opt is not None and not default_opt.eligible:
        # If default is excluded/unavailable, report savings vs best available
        reference = chosen
        savings_note = "default option not eligible; savings vs best available"
    else:
        reference = default_opt if default_opt is not None else chosen
        savings_note = ""

    if default_opt is not None:
        savings_vs_default = {
            "carbon_gco2eq_saved": float(default_opt.carbon_gco2eq - chosen.carbon_gco2eq),
            "cost_usd_saved": float(default_opt.cost_usd - chosen.cost_usd),
            "energy_kwh_saved": float(default_opt.energy_kwh - chosen.energy_kwh),
            "runtime_sec_change": float(chosen.runtime_sec - default_opt.runtime_sec),
            "note": savings_note,
        }
    else:
        savings_vs_default = {
            "carbon_gco2eq_saved": 0.0,
            "cost_usd_saved": 0.0,
            "energy_kwh_saved": 0.0,
            "runtime_sec_change": 0.0,
            "note": "default option not in candidate set",
        }

    explanation = (
        f"Complexity={complexity}; policy='{policy.name}'. "
        f"Chose {chosen.model_name} in {chosen.region}: "
        f"{chosen.carbon_gco2eq:.4f} gCO2e, ${chosen.cost_usd:.5f}, "
        f"{chosen.runtime_sec:.2f}s. "
        f"Eligible alternatives: {len(eligible_options)}; "
        f"blocked by constraints: {len(candidates) - len(eligible_options)}."
    )

    return RouteDecision(
        chosen=chosen,
        alternatives=alternatives,
        complexity=complexity,
        policy_name=policy.name,
        explanation=explanation,
        savings_vs_default=savings_vs_default,
    )


def _estimate_cost(model_name: str, tokens_in: int, tokens_out: int, runtime_sec: float) -> float:
    """Estimate USD cost: per-token pricing for gemini, GPU-hour for ollama."""
    pricing = {
        "gemini-2.0-flash": (0.10, 0.40),  # in, out per 1M
        "llama3.1:8b": (0.0, 0.0),
        "mistral:7b": (0.0, 0.0),
        "mixtral:8x7b": (0.0, 0.0),
        "llama3.2:3b": (0.0, 0.0),
    }
    in_rate, out_rate = pricing.get(model_name, (0.0, 0.0))
    if in_rate or out_rate:
        return (
            (tokens_in / 1_000_000) * in_rate
            + (tokens_out / 1_000_000) * out_rate
        )
    # Ollama: GPU-hour cost by model size
    gpu_hour = {
        "mixtral:8x7b": 2.50,
        "llama3.1:8b": 0.70,
        "mistral:7b": 0.70,
        "llama3.2:3b": 0.35,
    }.get(model_name, 0.70)
    return gpu_hour * (runtime_sec / 3600.0)
