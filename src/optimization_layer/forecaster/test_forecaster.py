"""
Tests for the carbon forecaster.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..common.data import load_carbon_series
from .evaluate import beats_seasonal_naive, evaluate_forecaster
from .model import CarbonForecaster, build_region_frame


def test_build_region_frame_columns():
    carbon = load_carbon_series()
    X, y = build_region_frame(carbon, horizon=24)
    expected = {"region", "hour", "day_of_week", "is_weekend", "lag_1h", "lag_3h", "lag_6h", "lag_24h", "lag_48h", "lag_168h"}
    assert expected.issubset(set(X.columns))
    assert len(X) == len(y)
    assert y.dtype == "float"


def test_fit_predict_shapes():
    carbon = load_carbon_series()
    fc = CarbonForecaster().fit(carbon)
    preds = fc.predict(carbon, horizon=24)
    assert set(preds.index) == set(carbon["region"].unique())
    assert len(preds) == len(carbon["region"].unique())


def test_forecast_returns_positive():
    carbon = load_carbon_series()
    fc = CarbonForecaster().fit(carbon)
    preds = fc.predict(carbon, horizon=48)
    assert (preds > 0).all()


def test_evaluate_forecaster_runs():
    carbon = load_carbon_series()
    results = evaluate_forecaster(carbon=carbon)
    for horizon in ("24h", "48h"):
        assert horizon in results
        for region, metrics in results[horizon].items():
            assert "model" in metrics
            assert "persistence" in metrics
            assert "seasonal_naive" in metrics


def test_beats_seasonal_naive_structure():
    carbon = load_carbon_series()
    results = evaluate_forecaster(carbon=carbon)
    out = beats_seasonal_naive(results)
    assert set(out.keys()) == {"24h", "48h"}
    assert set(out["24h"].keys()) == set(carbon["region"].unique())
