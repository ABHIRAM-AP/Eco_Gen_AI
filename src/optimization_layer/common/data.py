"""
Data loading for Layer 3 training data.

Loads the synthetic generator output (events.csv, prompts.csv,
carbon_series.csv) from `Synthetic_Data_Generator/out_full/`. Real events
in ecogen.db are never read here and never used for training.

Column contract matches the real events table exactly:

    id, model_name, task_type, tokens_in, tokens_out, runtime_sec,
    power_draw_watts, carbon_intensity, region, timestamp, provider,
    pue, gpu_model, num_gpus_used, batch_size, cost_usd, department,
    use_case, param_count_b, active_param_count_b
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd

from ..config import (
    CARBON_SERIES_CSV,
    EVENTS_CSV,
    OUT_FULL_DIR,
    PROMPTS_CSV,
    WS_PER_KWH,
)

EVENT_COLUMNS: list[str] = [
    "id",
    "model_name",
    "task_type",
    "tokens_in",
    "tokens_out",
    "runtime_sec",
    "power_draw_watts",
    "carbon_intensity",
    "region",
    "timestamp",
    "provider",
    "pue",
    "gpu_model",
    "num_gpus_used",
    "batch_size",
    "cost_usd",
    "department",
    "use_case",
    "param_count_b",
    "active_param_count_b",
]


def data_dir() -> Path:
    """Return the full-run synthetic data directory (raises if missing)."""
    if not OUT_FULL_DIR.exists():
        raise FileNotFoundError(
            f"Synthetic training data not found at {OUT_FULL_DIR}. "
            "Regenerate it with the generator (see README.md: "
            "'How to regenerate the training data') or use out/ for smoke tests."
        )
    return OUT_FULL_DIR


def load_events(path: Optional[Path] = None) -> pd.DataFrame:
    """Load synthetic events CSV with the full events-table column contract."""
    path = Path(path) if path is not None else EVENTS_CSV
    df = pd.read_csv(path, parse_dates=["timestamp"])
    missing = [c for c in EVENT_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"events.csv missing expected columns: {missing}")
    return df


def load_prompts(path: Optional[Path] = None) -> pd.DataFrame:
    """Load prompts.csv (event_id, prompt, complexity, cluster_id, is_duplicate_of)."""
    path = Path(path) if path is not None else PROMPTS_CSV
    df = pd.read_csv(path)
    expected = {"event_id", "prompt", "complexity", "cluster_id", "is_duplicate_of"}
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"prompts.csv missing expected columns: {missing}")
    return df


def load_carbon_series(path: Optional[Path] = None) -> pd.DataFrame:
    """Load carbon_series.csv (timestamp, region, carbon_intensity_gco2_per_kwh)."""
    path = Path(path) if path is not None else CARBON_SERIES_CSV
    df = pd.read_csv(path, parse_dates=["timestamp"])
    expected = {"timestamp", "region", "carbon_intensity_gco2_per_kwh"}
    missing = expected - set(df.columns)
    if missing:
        raise ValueError(f"carbon_series.csv missing expected columns: {missing}")
    return df


def load_all() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load events, prompts, and carbon series together."""
    return load_events(), load_prompts(), load_carbon_series()


def add_energy_kwh(df: pd.DataFrame) -> pd.DataFrame:
    """Add an energy_kwh column using the Layer 2 Tier 1 formula.

    energy_kWh = (power_draw_watts × pue × runtime_sec / 3.6e6)

    Follows Layer 2 (`src/analytical_engine/calculators/energy.py`): the measured
    power already reflects load, so we do not subtract an idle baseline here
    (the synthetic simulator already nets idle out). This keeps the formula
    consistent with the task spec.
    """
    df = df.copy()
    power = df["power_draw_watts"].fillna(0.0).clip(lower=0.0)
    runtime = df["runtime_sec"].fillna(0.0).clip(lower=0.0)
    pue = df["pue"].fillna(1.2).clip(lower=1.0)
    num_gpus = df["num_gpus_used"].fillna(1).clip(lower=1)
    df["energy_kwh"] = (power * pue * runtime * num_gpus) / WS_PER_KWH
    return df


def add_carbon_gco2eq(df: pd.DataFrame) -> pd.DataFrame:
    """Add operational carbon gCO2eq = energy_kwh × carbon_intensity."""
    df = df.copy()
    if "energy_kwh" not in df.columns:
        df = add_energy_kwh(df)
    ci = df["carbon_intensity"].fillna(0.0).clip(lower=0.0)
    df["carbon_gco2eq"] = df["energy_kwh"] * ci
    return df


__all__ = [
    "EVENT_COLUMNS",
    "data_dir",
    "load_events",
    "load_prompts",
    "load_carbon_series",
    "load_all",
    "add_energy_kwh",
    "add_carbon_gco2eq",
]
