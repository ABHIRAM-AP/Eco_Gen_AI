
"""Small test suite for the predictor package."""
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from features import (  # noqa: E402
    build_feature_frame,
    compute_tokens_out_avg,
    split_by_time,
)
from predictor import train, predict  # noqa: E402


def _make_df(n: int = 24) -> pd.DataFrame:
    """Small synthetic frame with a monotonic timestamp column."""
    return pd.DataFrame(
        {
            "model_name": (
                ["gemini-2.0-flash", "llama3.2:3b"] * ((n + 1) // 2)
            )[:n],
            "task_type": (["chat", "code"] * ((n + 1) // 2))[:n],
            "tokens_in": [10 * i for i in range(n)],
            "tokens_out": [5 * i for i in range(n)],
            "runtime_sec": [float(i) for i in range(n)],
            "power_draw_watts": [100.0 + i for i in range(n)],
            "pue": [1.2] * n,
            "num_gpus_used": [1] * n,
            "param_count_b": ([30.0, 3.0] * ((n + 1) // 2))[:n],
            "active_param_count_b": ([30.0, 3.0] * ((n + 1) // 2))[:n],
            "gpu_model": (["RTX4090", "T4"] * ((n + 1) // 2))[:n],
            "batch_size": [1] * n,
            "region": (["US-West", "UK"] * ((n + 1) // 2))[:n],
            "timestamp": pd.date_range(
                "2026-01-01", periods=n, freq="h", tz="UTC"
            ),
        }
    )


def test_no_leaked_columns():
    df = _make_df()
    lookup = compute_tokens_out_avg(df)

    X, y_lat, y_en, _ = build_feature_frame(df, lookup)

    for col in ["runtime_sec", "power_draw_watts"]:
        assert col not in X.columns, f"leaked input column: {col}"

    assert "tokens_out_avg" in X.columns


def test_time_split_no_overlap():
    df = _make_df()
    train_df, test_df = split_by_time(df, test_fraction=0.25)

    assert len(train_df) > 0 and len(test_df) > 0
    assert train_df["timestamp"].max() <= test_df["timestamp"].min()


def test_tokens_out_avg_fallback():
    df = _make_df()
    lookup = compute_tokens_out_avg(df)

    assert lookup("never", "seen") == df["tokens_out"].mean()


def test_predict_returns_two_columns(tmp_path):
    df = _make_df()

    train_df, test_df = split_by_time(df, test_fraction=0.25)

    lookup = compute_tokens_out_avg(train_df)

    X_train, y_lat_train, y_en_train, dummy_columns = build_feature_frame(
        train_df, lookup
    )

    X_test, y_lat_test, y_en_test, _ = build_feature_frame(
        test_df, lookup, dummy_columns
    )

    model_path = tmp_path / "model.joblib"

    train(
        X_train,
        X_test,
        y_lat_train,
        y_lat_test,
        y_en_train,
        y_en_test,
        model_path,
    )

    preds = predict(model_path, X_test)

    assert list(preds.columns) == ["latency_sec", "energy_Wh"]
    assert len(preds) == len(X_test)
    assert preds["latency_sec"].notna().all()
    assert preds["energy_Wh"].notna().all()
