"""
Time-based train / validation / test splits.

Rule (from CLAUDE.md): anything time-dependent uses time-based splits, never
random splits. The split is deterministic and ordered by timestamp.
"""

from __future__ import annotations

from typing import Optional

import pandas as pd

from .data import add_energy_kwh

TRAIN_FRACTION: float = 0.7
VAL_FRACTION: float = 0.15
TEST_FRACTION: float = 0.15


def _validate_fractions() -> None:
    total = TRAIN_FRACTION + VAL_FRACTION + TEST_FRACTION
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"Split fractions must sum to 1.0, got {total}")


def split_by_time(
    df: pd.DataFrame,
    time_col: str = "timestamp",
    train_fraction: float = TRAIN_FRACTION,
    val_fraction: float = VAL_FRACTION,
    test_fraction: float = TEST_FRACTION,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split a time-ordered DataFrame into train / val / test by timestamp.

    No shuffling. The earliest `train_fraction` of rows go to train, the next
    `val_fraction` to val, and the remainder to test. Returns copies sorted by
    time_col ascending.
    """
    _validate_fractions()
    df = df.sort_values(time_col).reset_index(drop=True)
    n = len(df)
    n_train = int(n * train_fraction)
    n_val = int(n * val_fraction)
    train = df.iloc[:n_train].copy()
    val = df.iloc[n_train : n_train + n_val].copy()
    test = df.iloc[n_train + n_val :].copy()
    return train, val, test


def split_events_by_time(
    df: pd.DataFrame,
    train_fraction: float = TRAIN_FRACTION,
    val_fraction: float = VAL_FRACTION,
    test_fraction: float = TEST_FRACTION,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split events by time and attach energy_kwh to each split."""
    train, val, test = split_by_time(
        df,
        time_col="timestamp",
        train_fraction=train_fraction,
        val_fraction=val_fraction,
        test_fraction=test_fraction,
    )
    return add_energy_kwh(train), add_energy_kwh(val), add_energy_kwh(test)


def assert_no_leakage(
    train: pd.DataFrame,
    val: pd.DataFrame,
    test: pd.DataFrame,
    time_col: str = "timestamp",
) -> None:
    """Assert that max(train) <= min(val) <= min(test) (no time-split leakage)."""
    train_max = pd.Timestamp(train[time_col].max())
    val_min = pd.Timestamp(val[time_col].min())
    val_max = pd.Timestamp(val[time_col].max())
    test_min = pd.Timestamp(test[time_col].min())
    if train_max > val_min:
        raise ValueError(
            f"Time-split leakage: train max {train_max} > val min {val_min}"
        )
    if val_max > test_min:
        raise ValueError(
            f"Time-split leakage: val max {val_max} > test min {test_min}"
        )
