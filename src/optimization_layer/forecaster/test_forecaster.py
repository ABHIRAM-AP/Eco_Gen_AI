"""Small test suite for the carbon forecaster."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

from forecaster import build_frame, split_by_time, forecast, greenest_hour  # noqa: E402


def _make_series(n_hours: int = 24 * 10) -> pd.DataFrame:
    """Small two-region hourly series with a daily cosine pattern."""
    base = pd.date_range("2026-01-01", periods=n_hours, freq="h", tz="UTC")
    rows = []
    for ts in base:
        hour = ts.hour
        cycle = 1.0 + 0.3 * math.cos(2 * math.pi * (hour - 19) / 24)
        for region, base_level in (("UK", 200.0), ("India", 650.0)):
            rows.append(
                {
                    "timestamp": ts,
                    "region": region,
                    "carbon_intensity_gco2_per_kwh": round(base_level * cycle, 2),
                }
            )
    return pd.DataFrame(rows)


def test_forecast_returns_hours_rows(tmp_path):
    df = _make_series()
    path = tmp_path / "carbon.csv"
    df.to_csv(path, index=False)

    fc = forecast("UK", hours=24, carbon_path=path)

    assert len(fc) == 24
    assert list(fc.columns) == ["timestamp", "predicted_carbon_intensity_gco2_per_kwh"]
    assert fc["timestamp"].is_monotonic_increasing
    assert fc["timestamp"].iloc[0] > df["timestamp"].max()


def test_greenest_hour_is_min_of_forecast(tmp_path):
    df = _make_series()
    path = tmp_path / "carbon.csv"
    df.to_csv(path, index=False)

    gh = greenest_hour("UK", hours=24, carbon_path=path)
    fc = forecast("UK", hours=24, carbon_path=path)

    assert gh["timestamp"] in fc["timestamp"].array
    assert gh["predicted_carbon_intensity_gco2_per_kwh"] == fc[
        "predicted_carbon_intensity_gco2_per_kwh"
    ].min()


def test_time_split_no_overlap():
    df = build_frame(_make_series())
    train, test = split_by_time(df)
    assert len(train) > 0 and len(test) > 0
    assert train["timestamp"].max() <= test["timestamp"].min()


def test_build_frame_no_leakage():
    df = build_frame(_make_series(n_hours=24 * 2))
    assert df["value_24h_ago"].notna().all()
    assert df["mean_24h"].notna().all()