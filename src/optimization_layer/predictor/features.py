"""
Data preparation for the energy/latency predictor.

Builds feature frames from synthetic events using only values known
before a run (model, task type, tokens_in, model parameters, GPU model
and count, batch size).  tokens_out is replaced by the training-data
average per (model, task_type).  runtime_sec and power_draw_watts are
never used as inputs (no data leakage).

Energy target uses the Layer 2 formula:
    energy_kWh = power_draw_watts * runtime_sec * pue * num_gpus / 3_600_000
converted to Wh (x 1000).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

_WS_PER_KWH = 3_600_000.0

_NUMERIC_FEATURES = [
    "tokens_in",
    "tokens_out_avg",
    "param_count_b",
    "active_param_count_b",
    "num_gpus_used",
    "batch_size",
]

_CAT_SPECS = [
    ("model_name", "model"),
    ("task_type", "task"),
    ("gpu_model", "gpu"),
    ("region", "region"),
]


def load_events(path: str | Path) -> pd.DataFrame:
    """Load events CSV, parse timestamps, drop rows missing required fields."""
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    required = [
        "runtime_sec",
        "power_draw_watts",
        "tokens_in",
        "timestamp",
        "pue",
        "num_gpus_used",
    ]
    df = df.dropna(subset=required).copy()
    return df.reset_index(drop=True)


def compute_tokens_out_avg(train_df: pd.DataFrame):
    """Return lookup(model, task) -> mean tokens_out from training data only.

    Falls back to the global training mean for unseen (model, task) pairs.
    """
    avg = train_df.groupby(["model_name", "task_type"])["tokens_out"].mean()
    global_mean = float(train_df["tokens_out"].mean())

    def lookup(model_name: str, task_type: str) -> float:
        try:
            return float(avg.loc[(model_name, task_type)])
        except KeyError:
            return global_mean

    return lookup


def split_by_time(
    df: pd.DataFrame, test_fraction: float = 0.2
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Older rows train, newer rows test (time-based split, no shuffling)."""
    df = df.sort_values("timestamp").reset_index(drop=True)
    n = len(df)
    n_test = max(1, int(round(n * test_fraction)))
    train = df.iloc[: n - n_test].copy()
    test = df.iloc[n - n_test :].copy()
    return train, test


def build_feature_frame(
    df: pd.DataFrame,
    tokens_out_lookup,
    dummy_columns: dict[str, list[str]] | None = None,
):
    """Build X, y_latency (sec), y_energy (Wh) from pre-run-known values.

    Returns (X, y_latency, y_energy, dummy_columns) so a later call can
    align test dummies to the training columns.
    """
    df = df.copy()
    df["tokens_out_avg"] = [
        tokens_out_lookup(m, t) for m, t in zip(df["model_name"], df["task_type"])
    ]

    # Energy target (Wh), Layer 2 Tier 1 formula
    energy_kwh = (
        df["power_draw_watts"]
        * df["runtime_sec"]
        * df["pue"]
        * df["num_gpus_used"]
    ) / _WS_PER_KWH
    y_energy = (energy_kwh * 1000.0).astype(float)
    y_latency = df["runtime_sec"].astype(float)

    X = df[_NUMERIC_FEATURES].copy()
    fitted: dict[str, list[str]] = {}

    for col, prefix in _CAT_SPECS:
        dummies = pd.get_dummies(df[col], prefix=prefix, drop_first=True)
        if dummy_columns is not None and prefix in dummy_columns:
            dummies = dummies.reindex(columns=dummy_columns[prefix], fill_value=0)
        fitted[prefix] = dummies.columns.tolist()
        X = pd.concat([X, dummies], axis=1)

    return X, y_latency, y_energy, fitted


def prepare(path: str | Path, test_fraction: float = 0.2):
    """Load, split by time, build train/test feature frames.

    Returns (X_train, X_test, y_lat_train, y_lat_test, y_en_train, y_en_test).
    """
    df = load_events(path)
    train, test = split_by_time(df, test_fraction)

    tokens_out_lookup = compute_tokens_out_avg(train)

    X_train, y_lat_train, y_en_train, dummy_columns = build_feature_frame(
        train, tokens_out_lookup
    )
    X_test, y_lat_test, y_en_test, _ = build_feature_frame(
        test, tokens_out_lookup, dummy_columns
    )

    return X_train, X_test, y_lat_train, y_lat_test, y_en_train, y_en_test