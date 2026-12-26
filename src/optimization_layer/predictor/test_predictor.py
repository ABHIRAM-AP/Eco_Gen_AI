"""
Tests for the energy / latency predictor.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..common.data import load_events
from ..common.splits import assert_no_leakage, split_events_by_time
from .evaluate import evaluate_predictor
from .model import LatencyEnergyPredictor, build_feature_frame, train_predictor


def test_feature_frame_columns():
    events = load_events()
    X, y = build_feature_frame(events)
    assert set(X.columns) == {
        "model_name",
        "gpu_model",
        "num_gpus_used",
        "batch_size",
        "tokens_in",
        "tokens_out",
        "region",
        "timestamp",
    }
    assert set(y.columns) == {"runtime_sec", "energy_kwh"}
    assert len(X) == len(y)


def test_time_split_no_leakage():
    events = load_events()
    train, val, test = split_events_by_time(events)
    assert_no_leakage(train, val, test)


def test_predictor_fit_predict(tmp_path: Path):
    events = load_events()
    predictor, _ = train_predictor(events, output_dir=tmp_path)
    X_sample = pd.DataFrame(
        [
            {
                "model_name": "gemini-2.0-flash",
                "gpu_model": "RTX4090",
                "num_gpus_used": 1,
                "batch_size": 1,
                "tokens_in": 100,
                "tokens_out": 200,
                "region": "US-West",
                "timestamp": pd.Timestamp("2026-09-14 10:00:00"),
            }
        ]
    )
    out = predictor.predict(X_sample)
    assert set(out.columns) == {"runtime_sec", "energy_kwh"}
    assert out["runtime_sec"].iloc[0] > 0
    assert out["energy_kwh"].iloc[0] >= 0


def test_predictor_metrics_sensible():
    events = load_events()
    predictor, _ = train_predictor(events)
    results = evaluate_predictor(events, predictor=predictor)
    for target in ("runtime_sec", "energy_kwh"):
        assert results[target]["r2"] > 0
        assert results[target]["mae"] >= 0
