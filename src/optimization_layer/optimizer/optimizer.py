from dataclasses import dataclass
from pathlib import Path
import pandas as pd
from typing import Optional

from src.optimization_layer.common.paths import DEFAULT_CARBON_CSV
from src.optimization_layer.forecaster.forecaster import greenest_hour


@dataclass
class Recommendation:
    """One actionable suggestion for an event or batch of events."""
    kind:str # green_time_shift | model_rightsize | batch | cache_duplicate
    title:str
    detail:str
    estimated_saving_co2_g:float=0.0
    estimated_saving_energy_Wh:float=0.0
    confidence:float=0.5
    event_id:Optional[int]=None

def recommend_green_time_shift(
    events: pd.DataFrame,
    carbon_path: str | Path = DEFAULT_CARBON_CSV,
) -> list[Recommendation]:
    """Suggest deferring each job to its region's greenest forecast hour."""
    recs: list[Recommendation] = []
    if events.empty:
        return recs

    regions = sorted(events["region"].dropna().unique().tolist())
    green = {r: greenest_hour(r, carbon_path=carbon_path) for r in regions}

    for _, row in events.iterrows():
        if any(pd.isna(row[c]) for c in ("carbon_intensity","power_draw_watts","pue","runtime_sec")):
            continue
        region = row["region"]
        gh = green[region]
        saved_intensity = max(0.0, row["carbon_intensity"] - gh["predicted_carbon_intensity_gco2_per_kwh"])
        if saved_intensity <= 0:
            continue
        energy_Wh = row["power_draw_watts"] * row["pue"] * row["runtime_sec"] / 3600.0
        recs.append(
            Recommendation(
                kind="green_time_shift",
                title="Defer job to greener hour",
                detail=(
                    f"Move {row['model_name']} ({row['task_type']}) in {region} to "
                    f"{gh['timestamp']} (predicted "
                    f"{gh['predicted_carbon_intensity_gco2_per_kwh']:.0f} gCO2/kWh)."
                ),
                estimated_saving_co2_g=saved_intensity * energy_Wh / 1000.0,
                estimated_saving_energy_Wh=energy_Wh,
                confidence=0.6,
                event_id=int(row["id"]) if "id" in row else None,
            )
        )
    return recs
def recommend(
    events: pd.DataFrame,
    prompts: Optional[pd.DataFrame] = None,
) -> list[Recommendation]:
    """Return actionable optimization recommendations for the given events."""
    recs: list[Recommendation] = []
    recs += recommend_green_time_shift(events)
    recs += recommend_model_rightsize(events)
    return recs

def recommend_model_rightsize(events: pd.DataFrame) -> list[Recommendation]:
    """Suggest switching small tasks on heavy models to a smaller one."""
    MODEL_SIZES: dict[str, tuple[float, float]] = {
    "gemini-2.0-flash": (30.0, 30.0),
    "mixtral:8x7b": (47.0, 13.0),
    "mistral:7b": (7.0, 7.0),
    "llama3.1:8b": (8.0, 8.0),
    "llama3.2:3b": (3.0, 3.0),
}
    SMALL_TASKS = {"chat", "summarization", "extraction"}
    HEAVY_MODEL_THRESHOLD = 8.0
    SMALL_MODEL = "llama3.2:3b"
    recs: list[Recommendation] = []
    
    if events.empty:
        return recs

    small_active = MODEL_SIZES[SMALL_MODEL][1]

    for _, row in events.iterrows():
        if any(pd.isna(row[c]) for c in ("carbon_intensity","power_draw_watts","pue","runtime_sec")):
            continue
        task = row["task_type"]
        if task not in SMALL_TASKS:
            continue
        params, active = MODEL_SIZES.get(row["model_name"], (0.0, 0.0))
        if active < HEAVY_MODEL_THRESHOLD:
            continue
        saving_frac = max(0.0, (active - small_active) / max(active, 1.0))
        energy_Wh = row["power_draw_watts"] * row["pue"] * row["runtime_sec"] / 3600.0
        recs.append(
            Recommendation(
                kind="model_rightsize",
                title="Switch to smaller model",
                detail=(
                    f"For {task} in {row['region']}, replace {row['model_name']} "
                    f"({active:.0f}B active params) with {SMALL_MODEL} "
                    f"({small_active:.0f}B active params)."
                ),
                estimated_saving_co2_g=saving_frac * energy_Wh * row["carbon_intensity"] / 1000.0,
                estimated_saving_energy_Wh=saving_frac * energy_Wh,
                confidence=0.7,
                event_id=int(row["id"]) if "id" in row else None,
            )
        )
    return recs