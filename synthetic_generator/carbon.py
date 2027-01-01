"""
Carbon intensity time series generator.
Produces hourly gCO2/kWh series per region with:
- Daily cosine cycle (evening peak)
- Weekend factor
- AR(1) lognormal noise
- Occasional high-carbon spike events (6-24h)
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional

from .config import (
    REGIONS,
    REGION_BY_NAME,
    GeneratorConfig,
    get_rng,
)


def generate_carbon_series(
    config: GeneratorConfig,
    rng: Optional[np.random.Generator] = None,
) -> pd.DataFrame:
    """
    Generate hourly carbon intensity series for all regions.

    Returns DataFrame with columns:
    - timestamp (UTC, hourly)
    - region
    - carbon_intensity_gco2_per_kwh
    """
    if rng is None:
        rng = get_rng(config.seed)

    start = pd.Timestamp(config.start_date, tz="UTC")
    end = start + pd.Timedelta(days=config.num_days)
    timestamps = pd.date_range(start, end, freq="h", inclusive="left", tz="UTC")

    rows = []
    for region_config in REGIONS:
        region = region_config.name
        base = region_config.base_carbon_intensity

        # Generate the series for this region
        series = _generate_region_series(
            timestamps=timestamps,
            base=base,
            config=config,
            rng=rng,
        )

        for ts, ci in zip(timestamps, series):
            rows.append({
                "timestamp": ts,
                "region": region,
                "carbon_intensity_gco2_per_kwh": round(ci, 2),
            })

    df = pd.DataFrame(rows)
    df = df.sort_values(["timestamp", "region"]).reset_index(drop=True)
    return df


def _generate_region_series(
    timestamps: pd.DatetimeIndex,
    base: float,
    config: GeneratorConfig,
    rng: np.random.Generator,
) -> np.ndarray:
    """Generate carbon intensity series for a single region."""
    n = len(timestamps)
    hours = np.arange(n)

    # 1. Daily cosine cycle (evening peak ~hour 18-20 local, but we're in UTC)
    # Peak at hour 19 UTC (afternoon in Europe, morning in US, evening in India)
    daily_cycle = 1.0 + config.carbon_daily_amplitude * np.cos(
        2 * np.pi * (hours - 19) / 24
    )

    # 2. Weekend factor (lower on weekends)
    # timestamps are UTC, so weekday() gives UTC weekday
    weekdays = timestamps.weekday.values  # 0=Mon, 6=Sun
    weekend_mask = weekdays >= 5
    weekend_factor = np.where(weekend_mask, config.carbon_weekend_factor, 1.0)

    # 3. AR(1) lognormal noise
    # Generate innovations
    eps = rng.lognormal(mean=0.0, sigma=config.carbon_ar1_sigma, size=n)
    # AR(1) process: x_t = phi * x_{t-1} + eps_t (in log space)
    log_noise = np.zeros(n)
    log_noise[0] = np.log(eps[0])
    for i in range(1, n):
        log_noise[i] = config.carbon_ar1_phi * log_noise[i-1] + np.log(eps[i])
    ar1_noise = np.exp(log_noise)

    # 4. Spike events (6-24h high-carbon periods)
    spike_mask = np.zeros(n, dtype=bool)
    spike_multiplier = np.ones(n)

    i = 0
    while i < n:
        if rng.random() < config.carbon_spike_prob_per_hour:
            # Start a spike
            duration = rng.integers(*config.carbon_spike_duration_hours)
            duration = min(duration, n - i)
            mult = rng.uniform(*config.carbon_spike_multiplier)
            spike_mask[i:i+duration] = True
            spike_multiplier[i:i+duration] = mult
            i += duration
        else:
            i += 1

    # Combine all components
    series = base * daily_cycle * weekend_factor * ar1_noise * spike_multiplier

    # Clip minimum
    series = np.maximum(series, config.carbon_min_clip)

    return series


def get_carbon_at_timestamp(
    carbon_df: pd.DataFrame,
    timestamp: pd.Timestamp,
    region: str,
) -> float:
    """
    Look up carbon intensity for a specific timestamp and region.
    Rounds timestamp to nearest hour.
    """
    ts_hour = timestamp.floor("h")
    match = carbon_df[
        (carbon_df["timestamp"] == ts_hour) &
        (carbon_df["region"] == region)
    ]
    if len(match) == 0:
        # Fallback to region base
        return REGION_BY_NAME[region].base_carbon_intensity
    return match.iloc[0]["carbon_intensity_gco2_per_kwh"]


def add_carbon_to_events(
    events_df: pd.DataFrame,
    carbon_df: pd.DataFrame,
) -> pd.DataFrame:
    """Add carbon_intensity column to events dataframe by joining on timestamp+region."""
    # Round event timestamps to hour
    events_df = events_df.copy()
    events_df["timestamp_hour"] = events_df["timestamp"].dt.floor("h")

    # Merge
    merged = events_df.merge(
        carbon_df,
        left_on=["timestamp_hour", "region"],
        right_on=["timestamp", "region"],
        how="left",
        suffixes=("", "_carbon"),
    )

    # Use the carbon series value, fallback to region base
    merged["carbon_intensity"] = merged["carbon_intensity_gco2_per_kwh"].fillna(
        merged["region"].map({r.name: r.base_carbon_intensity for r in REGIONS})
    )

    # Clean up
    merged = merged.drop(columns=["timestamp_hour", "carbon_intensity_gco2_per_kwh"])
    if "timestamp_carbon" in merged.columns:
        merged = merged.drop(columns=["timestamp_carbon"])

    return merged


if __name__ == "__main__":
    # Quick test
    from .config import get_config
    cfg = get_config(num_days=7, seed=42)
    df = generate_carbon_series(cfg)
    print(df.head(24))
    print(f"\nShape: {df.shape}")
    print(f"\nPer-region stats:")
    print(df.groupby("region")["carbon_intensity_gco2_per_kwh"].describe())