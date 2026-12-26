"""
Evaluate the energy / latency predictor on the time-based test split.

Reports MAE, MAPE, R2 per target and feature importances (for the final model).
Also reports prediction intervals via quantile-ish residuals.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error, r2_score

from ..common.data import load_events
from ..common.splits import split_events_by_time
from .model import LatencyEnergyPredictor, build_feature_frame, TARGETS


def _mape(y_true, y_pred) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = y_true != 0
    if not mask.any():
        return float("nan")
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])))


def evaluate_predictor(
    events: pd.DataFrame,
    predictor: LatencyEnergyPredictor | None = None,
) -> dict:
    """Evaluate predictor on the test split.

    Returns metrics per target: MAE, MAPE, R2, plus feature importances for
    the final model where available.
    """
    _, _, test_df = split_events_by_time(events)
    X_test, y_test = build_feature_frame(test_df)

    if predictor is None:
        from ..config import MODELS_DIR

        predictor = LatencyEnergyPredictor().load(MODELS_DIR)

    y_pred = predictor.predict(X_test)

    results: dict = {}
    for target in TARGETS:
        yt = y_test[target].to_numpy()
        yp = y_pred[target].to_numpy()
        results[target] = {
            "mae": float(mean_absolute_error(yt, yp)),
            "mape": float(_mape(yt, yp)),
            "r2": float(r2_score(yt, yp)),
            "n_test": int(len(yt)),
        }

        # Prediction interval: 90% interval from absolute residuals
        resid = np.abs(yt - yp)
        lo = np.percentile(yp - resid, 5)
        hi = np.percentile(yp + resid, 95)
        results[target]["pred_interval_5_95"] = [float(lo), float(hi)]

        # Feature importances (tree models expose feature_importances_ through the pipeline)
        pipe = predictor.models[target]
        try:
            importances = pipe.named_steps["reg"].feature_importances_
            results[target]["feature_importances"] = importances.tolist()
        except (AttributeError, KeyError):
            results[target]["feature_importances"] = None

    return results
