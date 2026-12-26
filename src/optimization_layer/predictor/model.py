"""
Energy / latency predictor models.

Baseline: linear regression. Final: gradient boosting (LightGBM if installed,
else HistGradientBoostingRegressor).

Targets: runtime_sec and energy_kwh. Energy uses the Layer 2 Tier 1 formula
(reused via common.data.add_energy_kwh), not a re-derived formula.

Features: model_name, gpu_model, num_gpus_used, batch_size, tokens_in,
tokens_out, region, hour-of-day.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ..config import HAS_LIGHTGBM, MODELS_DIR, SEED, WS_PER_KWH

TARGETS = ("runtime_sec", "energy_kwh")

NUMERIC_FEATURES = ["tokens_in", "tokens_out", "batch_size", "num_gpus_used"]
CATEGORICAL_FEATURES = ["model_name", "gpu_model", "region"]


class TimeFeatures(BaseEstimator, TransformerMixin):
    """Extract hour-of-day from a timestamp column."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = pd.DataFrame(X)
        ts = pd.to_datetime(X.iloc[:, 0])
        return ts.dt.hour.values.reshape(-1, 1).astype(float)


def build_feature_frame(events: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Build (X, y) from events.

    X contains model_name, gpu_model, num_gpus_used, batch_size, tokens_in,
    tokens_out, region, timestamp. y contains runtime_sec and energy_kwh
    (energy computed via the Layer 2 Tier 1 formula).
    """
    df = events.copy()
    df = _attach_energy(df)
    X = df[
        ["model_name", "gpu_model", "num_gpus_used", "batch_size", "tokens_in", "tokens_out", "region", "timestamp"]
    ].copy()
    y = df[["runtime_sec", "energy_kwh"]].copy()
    return X, y


def _attach_energy(df: pd.DataFrame) -> pd.DataFrame:
    if "energy_kwh" not in df.columns:
        from ..common.data import add_energy_kwh

        df = add_energy_kwh(df)
    return df


def _make_pipeline(model: BaseEstimator) -> Pipeline:
    return Pipeline(
        [
            (
                "features",
                ColumnTransformer(
                    transformers=[
                        ("time", TimeFeatures(), ["timestamp"]),
                        (
                            "cat",
                            OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                            CATEGORICAL_FEATURES,
                        ),
                        ("num", "passthrough", NUMERIC_FEATURES),
                    ],
                    remainder="drop",
                ),
            ),
            ("reg", model),
        ]
    )


class LatencyEnergyPredictor:
    """Predicts both runtime_sec and energy_kwh with one model per target."""

    def __init__(self, final: bool = True) -> None:
        self.final = final
        self.models: dict[str, Pipeline] = {}

    def fit(self, X: pd.DataFrame, y: pd.DataFrame) -> "LatencyEnergyPredictor":
        for target in TARGETS:
            if HAS_LIGHTGBM and self.final:
                model: BaseEstimator = LGBMRegressor(
                    n_estimators=300,
                    learning_rate=0.05,
                    num_leaves=31,
                    random_state=SEED,
                    n_jobs=-1,
                    verbosity=-1,
                )
            else:
                model = LinearRegression()
            pipe = _make_pipeline(model)
            pipe.fit(X, y[target])
            self.models[target] = pipe
        return self

    def predict(self, X: pd.DataFrame) -> pd.DataFrame:
        if not self.models:
            raise ValueError("LatencyEnergyPredictor not fitted yet.")
        out = pd.DataFrame(index=X.index)
        for target, pipe in self.models.items():
            out[target] = pipe.predict(X)
        return out

    def predict_runtime(self, X: pd.DataFrame) -> np.ndarray:
        return self.predict(X)["runtime_sec"].to_numpy()

    def predict_energy(self, X: pd.DataFrame) -> np.ndarray:
        return self.predict(X)["energy_kwh"].to_numpy()

    def save(self, dir_path: Path) -> dict[str, Path]:
        dir_path = Path(dir_path)
        dir_path.mkdir(parents=True, exist_ok=True)
        paths = {}
        for target, pipe in self.models.items():
            p = dir_path / f"predictor_{target}.joblib"
            joblib.dump(pipe, p)
            paths[target] = p
        return paths

    def load(self, dir_path: Path) -> "LatencyEnergyPredictor":
        dir_path = Path(dir_path)
        for target in TARGETS:
            self.models[target] = joblib.load(dir_path / f"predictor_{target}.joblib")
        return self


def train_predictor(
    events: pd.DataFrame,
    output_dir: Path | None = None,
) -> Tuple[LatencyEnergyPredictor, dict]:
    """Train runtime + energy predictor on the time-based train split."""
    from ..common.splits import split_events_by_time

    output_dir = Path(output_dir or MODELS_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_df, _, _ = split_events_by_time(events)
    X_train, y_train = build_feature_frame(train_df)

    predictor = LatencyEnergyPredictor(final=True).fit(X_train, y_train)
    paths = predictor.save(output_dir)

    metadata = {
        "component": "predictor",
        "seed": SEED,
        "train_rows": int(len(X_train)),
        "targets": TARGETS,
        "final": True,
        "artifacts": {k: str(v) for k, v in paths.items()},
    }
    import json
    from datetime import datetime, timezone

    metadata["trained_at"] = datetime.now(timezone.utc).isoformat()
    with (output_dir / "predictor_metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return predictor, metadata


def load_predictor(output_dir: Path | None = None) -> LatencyEnergyPredictor:
    output_dir = Path(output_dir or MODELS_DIR)
    return LatencyEnergyPredictor().load(output_dir)
