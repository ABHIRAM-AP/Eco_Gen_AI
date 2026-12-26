"""
Inference helpers for the energy / latency predictor.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import pandas as pd

from ..config import MODELS_DIR
from .model import LatencyEnergyPredictor, build_feature_frame


def load_predictor(output_dir: Path | None = None) -> LatencyEnergyPredictor:
    output_dir = Path(output_dir or MODELS_DIR)
    return LatencyEnergyPredictor().load(output_dir)


def predict(
    model_name: str,
    gpu_model: str,
    num_gpus_used: int,
    batch_size: int,
    tokens_in: int,
    tokens_out: int,
    region: str,
    timestamp,
    output_dir: Path | None = None,
) -> Tuple[float, float]:
    """Predict (runtime_sec, energy_kwh) for a single configuration."""
    pred = load_predictor(output_dir)
    X = pd.DataFrame(
        [
            {
                "model_name": model_name,
                "gpu_model": gpu_model,
                "num_gpus_used": num_gpus_used,
                "batch_size": batch_size,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "region": region,
                "timestamp": timestamp,
            }
        ]
    )
    out = pred.predict(X)
    return float(out["runtime_sec"].iloc[0]), float(out["energy_kwh"].iloc[0])
