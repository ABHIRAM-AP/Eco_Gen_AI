"""
Evaluate the carbon forecaster with rolling-origin evaluation.

Compares the gradient-boosting model against persistence and seasonal-naive
baselines on MAE and MAPE per region, per horizon. If the model does not beat
seasonal-naive, that is reported honestly.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from ..common.data import load_carbon_series
from .model import CarbonForecaster, build_region_frame, HORIZONS


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    mask = y_true != 0
    if not mask.any():
        return float("nan")
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])))


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    mask = ~np.isnan(y_pred)
    if not mask.any():
        return {"mae": float("nan"), "mape": float("nan")}
    yt, yp = y_true[mask], y_pred[mask]
    return {"mae": float(np.mean(np.abs(yt - yp))), "mape": float(_mape(yt, yp))}


def _persistence_at(carbon: pd.DataFrame, region: str, ts: pd.Timestamp) -> Optional[float]:
    """Last observed value at or before `ts` for a region."""
    g = carbon[carbon["region"] == region].sort_values("timestamp")
    g = g[g["timestamp"] <= ts]
    if len(g) == 0:
        return None
    return float(g.iloc[-1]["carbon_intensity_gco2_per_kwh"])


def _seasonal_naive_at(carbon: pd.DataFrame, region: str, ts: pd.Timestamp) -> Optional[float]:
    """Same hour on the previous day for a region."""
    base = ts - pd.Timedelta(days=1)
    match = carbon[(carbon["region"] == region) & (carbon["timestamp"] == base)]
    if len(match) == 0:
        return None
    return float(match.iloc[0]["carbon_intensity_gco2_per_kwh"])


def evaluate_forecaster(
    carbon: pd.DataFrame | None = None,
    forecaster: CarbonForecaster | None = None,
) -> dict:
    """Rolling-origin evaluation of model vs baselines.

    Holds out the last 20% of time (per region) as the evaluation origin.
    For each held-out timestamp, predicts horizon hours ahead and compares
    model vs persistence vs seasonal-naive against the actual future value.
    Returns {horizon_h: {region: {model/persistence/seasonal_naive: {mae, mape}}}}.
    """
    if carbon is None:
        carbon = load_carbon_series()
    if forecaster is None:
        forecaster = CarbonForecaster().fit(carbon)

    results: dict = {}
    for horizon in HORIZONS:
        horizon_results: dict = {}
        for region in sorted(carbon["region"].unique()):
            g = carbon[carbon["region"] == region].sort_values("timestamp").reset_index(drop=True)
            n = len(g)
            n_eval = max(50, int(n * 0.2))
            eval_start_idx = n - n_eval

            y_true, y_model, y_persist, y_seasonal = [], [], [], []
            for i in range(eval_start_idx, n - horizon):
                row = g.iloc[i]
                ts = row["timestamp"]
                target_ts = ts + pd.Timedelta(hours=horizon)
                # actual future value
                future = g[g["timestamp"] == target_ts]
                if len(future) == 0:
                    continue
                y_true.append(float(future.iloc[0]["carbon_intensity_gco2_per_kwh"]))

                # model: predict from last state at `ts`
                model_pred = forecaster.predict(
                    g.iloc[: i + 1], horizon=horizon, as_of=ts
                )
                y_model.append(float(model_pred[region]))

                y_persist.append(_persistence_at(carbon, region, ts))
                y_seasonal.append(_seasonal_naive_at(carbon, region, target_ts))

            horizon_results[region] = {
                "model": _metrics(np.array(y_true), np.array(y_model)),
                "persistence": _metrics(np.array(y_true), np.array(y_persist)),
                "seasonal_naive": _metrics(np.array(y_true), np.array(y_seasonal)),
            }
        results[f"{horizon}h"] = horizon_results
    return results


def beats_seasonal_naive(results: dict) -> dict:
    """Per horizon, whether the model beats seasonal-naive on MAE (per region)."""
    out = {}
    for horizon, regions in results.items():
        out[horizon] = {}
        for region, metrics in regions.items():
            model_mae = metrics["model"]["mae"]
            sn_mae = metrics["seasonal_naive"]["mae"]
            out[horizon][region] = {
                "model_beats_seasonal_naive": (
                    bool(model_mae < sn_mae) if model_mae == model_mae and sn_mae == sn_mae else False
                ),
                "model_mae": model_mae,
                "seasonal_naive_mae": sn_mae,
            }
    return out
