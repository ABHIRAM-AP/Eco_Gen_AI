"""
Train all Layer 3 models end-to-end.

Runs training for each component in sequence and persists artifacts.
Skips any component whose required optional dependency is not available,
recording the choice in the metadata.

Usage:
    uv run python -m layer3.optimization_layer.train_all

or from the project root:
    python -m src.optimization_layer.train_all
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from ...common.data import load_events, load_prompts, load_carbon_series
from ...common.splits import split_events_by_time, assert_no_leakage

from . import config as cfg_mod
from .classifier.train import train_classifier, BaselineClassifier, FinalClassifier
from .predictor.train import train_predictor, LatencyEnergyPredictor
from .forecaster.train import train_forecaster, CarbonForecaster
MODELS_DIR = cfg_mod.MODELS_DIR
REPORTS_DIR = cfg_mod.REPORTS_DIR

# Ensure output directories exist
MODELS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _run_component(name: str, fn, *args: Any, **kwargs: Any) -> dict:
    """Run a training function and capture metadata.

    Returns a dict with the component metadata or the failure record.
    """
    try:
        result = fn(*args, **kwargs)
        if isinstance(result, tuple):
            primary = result[0]
        else:
            primary = result
        return {
            "status": "success",
            "name": name,
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "result": primary,
        }
    except Exception as exc:
        return {
            "status": "failed",
            "name": name,
            "error": str(exc),
            "failed_at": datetime.now(timezone.utc).isoformat(),
        }


def run_all(
    events: pd.DataFrame | None = None,
    prompts: pd.DataFrame | None = None,
    carbon: pd.DataFrame | None = None,
) -> dict:
    """Train all Layer 3 components and return metadata.

    Parameters:
        events: events DataFrame (loaded from out_full if None).
        prompts: prompts DataFrame (loaded from out_full if None).
        carbon: carbon series DataFrame (loaded from out_full if None).
    """
    events = events or load_events()
    prompts = prompts or load_prompts()
    carbon = carbon or load_carbon_series()

    # sanity
    print(f"Events: {len(events)} | Prompts: {len(prompts)} | Carbon rows: {len(carbon)}")

    results: dict[str, dict] = {}

    # 1. Complexity classifier (requires only sklearn; LGBM optional)
    print("\n--- Training complexity classifier ---")
    results["classifier"] = _run_component(
        "classifier",
        train_classifier,
        events,
        prompts,
    )

    # 2. Latency / energy predictor (requires LightGBM; falls back to LinearRegression)
    print("\n--- Training energy / latency predictor ---")
    results["predictor"] = _run_component(
        "predictor",
        train_predictor,
        events,
    )

    # 3. Carbon forecaster (always trains — may fall back to HistGradientBoosting)
    print("\n--- Training carbon forecaster ---")
    results["forecaster"] = _run_component(
        "forecaster",
        train_forecaster,
        carbon,
    )

    # 4. Semantic cache (no training; initializes from scratch)
    print("\n--- Initializing semantic cache ---")
    results["cache"] = _run_component(
        "cache",
        lambda: None,
    )

    # Save a JSON summary
    summary_path = MODELS_DIR / "train_all_summary.json"
    summary = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "seed": cfg_mod.SEED,
        "data_hash": cfg_mod._data_hash(events),
        "components": {k: v["status"] for k, v in results.items()},
    }
    summary_path.write_text(json.dumps(summary, indent=2))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "train_all_summary.json").write_text(json.dumps(summary, indent=2))

    # Human-readable report
    lines = ["Layer 3 Train All Summary", "=" * 40]
    for name, md in results.items():
        status = md["status"]
        lines.append(f"{name}: {status}")
        if status == "failed":
            lines.append(f"  error: {md.get('error', 'unknown')}")
    lines.append("")
    (REPORTS_DIR / "train_all_report.txt").write_text("\n".join(lines))

    print("\n" + "\n".join(lines))
    return summary


def main() -> None:
    """Entry point when run as a script."""
    import sys

    summary = run_all()
    # pretty-print
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
