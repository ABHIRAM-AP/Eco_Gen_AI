"""
Carbon intensity forecaster models.

Builds a supervised frame from the hourly carbon series with lag, hour-of-day,
day-of-week and region features, then fits one gradient-boosting model per
horizon (24h and 48h). Baselines: persistence and seasonal-naive (same hour
previous day).

Rolling-origin evaluation is time-based (no random splits).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.preprocessing import OneHotEncoder

from ..config import HAS_LIGHTGBM, MODELS_DIR, SEED

HORIZONS = (24, 48)
LAG_HOURS = (1, 3, 6, 24, 48, 168)


def build_region_frame(
    carbon: pd.DataFrame,
    horizon: int = 24,
) -> Tuple[pd.DataFrame, pd.Series]:
    """Build a supervised frame for one horizon.

    Features at time t predict carbon intensity at t + horizon hours, per
    region. Returns (X, y) sorted by timestamp.
    """
    df = carbon.sort_values(["region", "timestamp"]).reset_index(drop=True)
    frames = []
    for region, g in df.groupby("region"):
        g = g.sort_values("timestamp").reset_index(drop=True)
        g = g.assign(
            region=region,
            hour=g["timestamp"].dt.hour,
            day_of_week=g["timestamp"].dt.day_of_week,
            is_weekend=(g["timestamp"].dt.day_of_week >= 5).astype(int),
            target=g["carbon_intensity_gco2_per_kwh"].shift(-horizon),
        )
        for lag in LAG_HOURS:
            g[f"lag_{lag}h"] = g["carbon_intensity_gco2_per_kwh"].shift(lag)
        frames.append(g)
    df = pd.concat(frames, ignore_index=True)
    df = df.dropna(subset=["target"] + [f"lag_{lag}h" for lag in LAG_HOURS])
    feature_cols = ["region", "hour", "day_of_week", "is_weekend"] + [
        f"lag_{lag}h" for lag in LAG_HOURS
    ]
    X = df[feature_cols].copy()
    y = df["target"].astype(float)
    return X, y


def _make_model() -> BaseEstimator | RegressorMixin:
    if HAS_LIGHTGBM:
        return LGBMRegressor(
            n_estimators=300,
            learning_rate=0.05,
            num_leaves=31,
            random_state=SEED,
            n_jobs=-1,
            verbosity=-1,
        )
    from sklearn.ensemble import HistGradientBoostingRegressor

    return HistGradientBoostingRegressor(
        max_iter=300,
        learning_rate=0.05,
        max_depth=None,
        random_state=SEED,
    )


class CarbonForecaster:
    """One gradient-boosting model per horizon."""

    def __init__(self) -> None:
        self.models: dict[int, object] = {}

    def fit(self, carbon: pd.DataFrame) -> "CarbonForecaster":
        for horizon in HORIZONS:
            X, y = build_region_frame(carbon, horizon=horizon)
            model = _make_model()
            # OneHot encode region; reset indices so data and labels align.
            enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
            region_enc = enc.fit_transform(X[["region"]])
            region_cols = [f"region_{c}" for c in enc.categories_[0]]
            X_enc = pd.DataFrame(region_enc, columns=region_cols)
            X_num = X.drop(columns=["region"]).reset_index(drop=True)
            X_full = pd.concat([X_enc, X_num], axis=1)
            model.fit(X_full, y.reset_index(drop=True).to_numpy())
            self.models[horizon] = (model, enc, region_cols)
        return self

    def predict(
        self,
        carbon: pd.DataFrame,
        horizon: int,
        as_of: Optional[pd.Timestamp] = None,
    ) -> pd.Series:
        """Predict carbon intensity `horizon` hours ahead for the last known
        state per region (or at `as_of` if given).

        Returns a Series indexed by region with predicted carbon intensity.
        """
        model, enc, region_cols = self.models[horizon]
        df = carbon.sort_values(["region", "timestamp"]).reset_index(drop=True)
        rows = []
        for region, g in df.groupby("region"):
            g = g.sort_values("timestamp").reset_index(drop=True)
            if as_of is not None:
                g = g[g["timestamp"] <= as_of]
            if len(g) == 0:
                continue
            last = g.iloc[-1]
            row = {
                "region": region,
                "hour": last["timestamp"].hour,
                "day_of_week": last["timestamp"].day_of_week,
                "is_weekend": int(last["timestamp"].day_of_week >= 5),
                "timestamp": last["timestamp"],
            }
            for lag in LAG_HOURS:
                match = g[g["timestamp"] <= last["timestamp"] - pd.Timedelta(hours=lag)]
                row[f"lag_{lag}h"] = (
                    match.iloc[-1]["carbon_intensity_gco2_per_kwh"] if len(match) else last["carbon_intensity_gco2_per_kwh"]
                )
            rows.append(row)
        feat = pd.DataFrame(rows)
        region_enc = enc.transform(feat[["region"]])
        region_cols_df = pd.DataFrame(region_enc, columns=region_cols, index=feat.index)
        feat_num = feat.drop(columns=["region", "timestamp"]).reset_index(drop=True)
        X_full = pd.concat([region_cols_df, feat_num], axis=1)
        preds = model.predict(X_full)
        return pd.Series(preds, index=feat["region"])


def train_forecaster(
    carbon: pd.DataFrame,
    output_dir: Path | None = None,
) -> Tuple[CarbonForecaster, dict]:
    """Train forecaster on all available carbon history."""
    output_dir = Path(output_dir or MODELS_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    forecaster = CarbonForecaster().fit(carbon)
    for horizon in HORIZONS:
        joblib.dump(
            forecaster.models[horizon],
            output_dir / f"forecaster_{horizon}h.joblib",
        )

    metadata = {
        "component": "forecaster",
        "seed": SEED,
        "horizons": list(HORIZONS),
        "regions": sorted(carbon["region"].unique().tolist()),
        "n_rows": int(len(carbon)),
        "artifacts": {
            f"{h}h": str(output_dir / f"forecaster_{h}h.joblib") for h in HORIZONS
        },
    }
    import json
    from datetime import datetime, timezone

    metadata["trained_at"] = datetime.now(timezone.utc).isoformat()
    with (output_dir / "forecaster_metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return forecaster, metadata


def load_forecaster(output_dir: Path | None = None) -> CarbonForecaster:
    output_dir = Path(output_dir or MODELS_DIR)
    forecaster = CarbonForecaster()
    for horizon in HORIZONS:
        forecaster.models[horizon] = joblib.load(
            output_dir / f"forecaster_{horizon}h.joblib"
        )
    return forecaster
