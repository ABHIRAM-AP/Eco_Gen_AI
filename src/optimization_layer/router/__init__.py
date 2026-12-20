"""
Router: choose the lowest-carbon (model, region) option within constraints.

Flow: load company policy -> cache check -> classify complexity -> enumerate
(model, region) options -> predict energy/latency -> use forecasted carbon ->
compute gCO2e and cost per option -> choose lowest-carbon option within
latency/cost/quality constraints -> return decision + explanation +
alternatives + estimated savings vs default.
"""

from .route import RouteRequest, RouteDecision, route

__all__ = ["RouteRequest", "RouteDecision", "route"]
