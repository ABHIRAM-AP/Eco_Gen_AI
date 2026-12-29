"""
Layer 3 router — recommends a (model, region, time) route for an inference job.
Rules only, no ML model calls. Reuses the trained predictor for energy/latency.
"""

from .router import RouterRequest,RouterResponse,capable_models,route

__all__ = ["RouterRequest", "RouterResponse", "capable_models", "route"]