"""
Inference helpers for the carbon forecaster.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd

from ..config import MODELS_DIR
from .model import CarbonForecaster, HORIZONS, load_forecaster as _load_forecaster


def load_forecaster(output_dir: Path | None = None) -> CarbonForecaster:
    return _load_forecaster(output_dir)


def forecast(
    carbon: pd.DataFrame,
    region: str,
    horizon: int = 24,
    output_dir: Path | None = None,
    as_of: Optional[pd.Timestamp] = None,
) -> float:
    """Predict carbon intensity `horizon` hours ahead for one region.

    Returns a single gCO2/kWh value.
    """
    if horizon not in HORIZONS:
        raise ValueError(f"horizon must be one of {HORIZONS}, got {horizon}")
    fc = load_forecaster(output_dir)
    preds = fc.predict(carbon, horizon=horizon, as_of=as_of)
    return float(preds[region])
