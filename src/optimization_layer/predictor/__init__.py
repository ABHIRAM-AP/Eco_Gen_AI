"""
Energy / latency predictor.

Predicts runtime_sec and energy_kwh from model, GPU, batch, tokens and region.
Baseline: linear regression. Final: gradient boosting (LightGBM or
HistGradientBoosting). Energy uses the Layer 2 Tier 1 formula.
"""

from .model import LatencyEnergyPredictor, build_feature_frame, train_predictor, load_predictor
from .infer import predict

__all__ = [
    "LatencyEnergyPredictor",
    "build_feature_frame",
    "train_predictor",
    "load_predictor",
    "predict",
]
