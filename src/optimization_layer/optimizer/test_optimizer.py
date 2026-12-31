"""Small test suite for the Layer 3 optimizer."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from optimizer import (  # noqa: E402
    Recommendation,
    recommend,
    recommend_green_time_shift,
    recommend_model_rightsize,
)


def _row(**overrides):
    base = dict(
        id=1,
        model_name="gemini-2.0-flash",
        task_type="chat",
        runtime_sec=2.0,
        power_draw_watts=100.0,
        carbon_intensity=400.0,
        region="UK",
        pue=1.1,
    )
    base.update(overrides)
    return base


def test_model_rightsize_triggers_on_heavy_chat():
    events = pd.DataFrame([_row(model_name="gemini-2.0-flash", task_type="chat")])
    recs = recommend_model_rightsize(events)
    assert len(recs) == 1
    assert recs[0].kind == "model_rightsize"
    assert recs[0].estimated_saving_co2_g > 0
    assert recs[0].estimated_saving_energy_Wh > 0


def test_model_rightsize_skips_light_model():
    events = pd.DataFrame([_row(model_name="llama3.2:3b")])
    recs = recommend_model_rightsize(events)
    assert recs == []


def test_model_rightsize_skips_non_chat_task():
    events = pd.DataFrame([_row(model_name="gemini-2.0-flash", task_type="code")])
    recs = recommend_model_rightsize(events)
    assert recs == []


def test_green_time_shift_uses_temp_csv(tmp_path):
    events = pd.DataFrame([_row(task_type="code", carbon_intensity=600.0)])
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2026-01-01", periods=50, freq="h", tz="UTC"),
            "region": "UK",
            "carbon_intensity_gco2_per_kwh": 100.0,
        }
    )
    path = tmp_path / "carbon.csv"
    df.to_csv(path, index=False)
    recs = recommend_green_time_shift(events, carbon_path=path)
    assert len(recs) == 1
    assert recs[0].kind == "green_time_shift"
    assert recs[0].estimated_saving_co2_g > 0


def test_recommend_combines_rules():
    events = pd.DataFrame([_row()])
    recs = recommend(events)
    assert isinstance(recs, list)
    assert all(isinstance(r, Recommendation) for r in recs)


def test_recommend_skips_missing_values():
    events = pd.DataFrame([_row(power_draw_watts=None)])
    recs = recommend(events)
    assert recs == []