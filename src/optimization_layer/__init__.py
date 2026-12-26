"""
EcoGen-AI Layer 3 Optimization Layer.

ML-powered optimization on top of the tracking system: prompt optimization,
model routing, carbon-aware routing and region routing.

Modules: common, classifier, predictor, forecaster, router, optimizer.
"""

from . import common  # noqa: F401

__all__ = ["common"]
