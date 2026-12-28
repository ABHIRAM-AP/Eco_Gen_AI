"""
Carbon intensity forecaster (Layer 3).

Predicts hourly gCO2/kWh for the next 24 hours per region using only
values known before each prediction time (no future data).

Features: region, hour, day of week, carbon value 24h earlier, mean of
the previous 24 values.

Baseline: same hour yesterday (value 24h earlier). Compared with a
random forest on MAE over a time-based (non-random) split; the better
model is kept for forecasting.

Data is synthetic; reported metrics are optimistic until validated on
real data.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

DEFAULT_CARBON_CSV = (
    Path(__file__).resolve().parents[3]
    / "Synthetic_Data_Generator "
    / "out_full"
    / "carbon_series.csv"
)

HOURS_AHEAD = 24
TEST_FRACTION = 0.2
RANDOM_STATE = 42


def load_carbon(path: str | Path = DEFAULT_CARBON_CSV) -> pd.DataFrame:
    """Load the hourly carbon intensity series per region."""
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values(["region", "timestamp"]).reset_index(drop=True)
    return df


def build_frame(carbon_df: pd.DataFrame) -> pd.DataFrame:
    """Build a feature/target frame with no future data leakage.

    Features per (region, timestamp): region, hour, day of week,
    carbon value 24h earlier, mean of the previous 24 values.
    Target: carbon intensity at that timestamp.
    """
    frames = []
    for region, group in carbon_df.groupby("region"):
        group = group.sort_values("timestamp").reset_index(drop=True)
        value = group["carbon_intensity_gco2_per_kwh"].astype(float)
        frames.append(
            pd.DataFrame(
                {
                    "region": region,
                    "timestamp": group["timestamp"],
                    "hour": group["timestamp"].dt.hour,
                    "day_of_week": group["timestamp"].dt.day_of_week,
                    "value_24h_ago": value.shift(24),
                    "mean_24h": value.shift(1).rolling(24).mean(),
                    "target": value,
                }
            )
        )
    df = pd.concat(frames, ignore_index=True)
    df = df.dropna(subset=["value_24h_ago", "mean_24h", "target"]).reset_index(drop=True)
    return df


def split_by_time(df: pd.DataFrame, test_fraction: float = TEST_FRACTION):
    """Older rows train, newer rows test; no shuffling, no random split."""
    df = df.sort_values("timestamp").reset_index(drop=True)
    n = len(df)
    n_test = max(1, int(round(n * test_fraction)))
    return df.iloc[: n - n_test].copy(), df.iloc[n - n_test :].copy()


def _region_dummies(series: pd.Series, columns: list[str]) -> pd.DataFrame:
    """One-hot encode region aligned to a fixed set of region columns."""
    dummies = pd.get_dummies(series, prefix="region")
    for col in columns:
        if col not in dummies.columns:
            dummies[col] = 0.0
    return dummies[columns]


def _train(carbon_df: pd.DataFrame) -> dict:
    """Train baseline + random forest; keep the better by test MAE."""
    df = build_frame(carbon_df)
    train_df, test_df = split_by_time(df)

    numeric_cols = ["hour", "day_of_week", "value_24h_ago", "mean_24h"]
    region_cols = sorted(train_df["region"].unique().tolist())
    x_columns = numeric_cols + [f"region_{c}" for c in region_cols]

    X_train = pd.concat(
        [train_df[numeric_cols], _region_dummies(train_df["region"], region_cols)], axis=1
    )
    X_train.columns = x_columns
    X_test = pd.concat(
        [test_df[numeric_cols], _region_dummies(test_df["region"], region_cols)], axis=1
    )
    X_test.columns = x_columns
    y_train = train_df["target"].astype(float)
    y_test = test_df["target"].astype(float)

    # Baseline: same hour yesterday = value 24h earlier.
    baseline_pred = X_test["value_24h_ago"].astype(float)
    baseline_mae = float(mean_absolute_error(y_test, baseline_pred))

    # Random forest.
    rf = RandomForestRegressor(n_estimators=100, random_state=RANDOM_STATE)
    rf.fit(X_train, y_train)
    rf_mae = float(mean_absolute_error(y_test, rf.predict(X_test)))

    # Keep the better model (baseline wins ties for simplicity).
    if baseline_mae <= rf_mae:
        family = "baseline"
        test_mae = baseline_mae
        model = None
    else:
        family = "random_forest"
        test_mae = rf_mae
        model = rf

    return {
        "family": family,
        "model": model,
        "x_columns": x_columns,
        "region_cols": region_cols,
        "baseline_mae": baseline_mae,
        "rf_mae": rf_mae,
        "test_mae": test_mae,
    }


def _feature_row(region, timestamp, value_24h_ago, mean_24h, trained) -> pd.DataFrame:
    row = pd.DataFrame(
        {
            "hour": [int(timestamp.hour)],
            "day_of_week": [int(timestamp.day_of_week)],
            "value_24h_ago": [float(value_24h_ago)],
            "mean_24h": [float(mean_24h)],
        }
    )
    dummies = _region_dummies(pd.Series([region]), trained["region_cols"])
    dummies.columns = [f"region_{c}" for c in dummies.columns]
    row = pd.concat([row, dummies.reset_index(drop=True)], axis=1)
    return row[trained["x_columns"]]


def forecast(region: str, hours: int = HOURS_AHEAD, carbon_path: str | Path = DEFAULT_CARBON_CSV) -> pd.DataFrame:
    """Predict hourly gCO2/kWh for the next ``hours`` hours for ``region``.

    Uses only values known before each prediction time. Returns a
    DataFrame with columns ``timestamp`` and
    ``predicted_carbon_intensity_gco2_per_kwh``.
    """
    carbon_df = load_carbon(carbon_path)
    trained = _train(carbon_df)

    region_df = carbon_df[carbon_df["region"] == region].sort_values("timestamp").reset_index(drop=True)
    if region_df.empty:
        raise ValueError(f"No carbon data for region: {region}")

    last_ts = region_df["timestamp"].iloc[-1]
    values = region_df["carbon_intensity_gco2_per_kwh"].astype(float).tolist()
    window = values[-24:]  # most recent 24 values, chronological

    results = []
    for h in range(1, hours + 1):
        ts = last_ts + pd.Timedelta(hours=h)
        value_24h_ago = window[0]
        mean_24h = sum(window) / len(window)

        if trained["family"] == "baseline":
            pred = value_24h_ago
        else:
            pred = float(
                trained["model"].predict(_feature_row(region, ts, value_24h_ago, mean_24h, trained))[0]
            )

        results.append(
            {
                "timestamp": ts,
                "predicted_carbon_intensity_gco2_per_kwh": round(pred, 2),
            }
        )
        window = window[1:] + [pred]

    return pd.DataFrame(results)


def greenest_hour(region: str, hours: int = HOURS_AHEAD, carbon_path: str | Path = DEFAULT_CARBON_CSV) -> dict:
    """Return the forecast hour with the lowest predicted carbon intensity.

    Returns {"timestamp": <pd.Timestamp>, "predicted_carbon_intensity_gco2_per_kwh": <float>}.
    """
    fc = forecast(region, hours=hours, carbon_path=carbon_path)
    col = fc["predicted_carbon_intensity_gco2_per_kwh"]
    row = fc.iloc[int(col.to_numpy().argmin())]
    return {
        "timestamp": row["timestamp"],
        "predicted_carbon_intensity_gco2_per_kwh": float(row["predicted_carbon_intensity_gco2_per_kwh"]),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Forecast carbon intensity per region")
    parser.add_argument("--region", required=True, help="Region to forecast")
    parser.add_argument("--hours", type=int, default=HOURS_AHEAD, help="Hours ahead to forecast")
    args = parser.parse_args()

    fc = forecast(args.region, hours=args.hours)
    print(fc.to_string(index=False))
    gh = greenest_hour(args.region, hours=args.hours)
    print(
        f"\nGreenest hour: {gh['timestamp']} -> "
        f"{gh['predicted_carbon_intensity_gco2_per_kwh']} gCO2/kWh"
    )