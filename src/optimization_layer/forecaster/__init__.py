"""
Carbon intensity forecaster.

Hourly carbon_intensity per region, 24h and 48h horizons.
Baselines: persistence and seasonal-naive. Model: gradient boosting with lag,
hour-of-day, day-of-week features, region as a feature. Rolling-origin eval.
"""

from .model import CarbonForecaster, build_region_frame
from .infer import forecast

__all__ = ["CarbonForecaster", "build_region_frame", "forecast"]
