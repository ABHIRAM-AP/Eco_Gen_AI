"""
Traffic/timestamp generator for synthetic events.
Produces timestamps with:
- Department-specific hourly profiles
- Weekday heavy / weekend light
- Occasional spikes
- Slow upward trend
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from datetime import datetime
from typing import Optional

from .config import (
    DEPARTMENTS,
    REGIONS,
    REGION_BY_NAME,
    GeneratorConfig,
    get_rng,
)


def generate_timestamps(
    config: GeneratorConfig,
    rng: Optional[np.random.Generator] = None,
) -> pd.DataFrame:
    """
    Generate event timestamps with department labels.

    Returns DataFrame with columns:
    - timestamp (UTC)
    - department
    """
    if rng is None:
        rng = get_rng(config.seed)

    # Total hours in the period
    start = pd.Timestamp(config.start_date, tz="UTC")
    end = start + pd.Timedelta(days=config.num_days)
    all_hours = pd.date_range(start, end, freq="h", inclusive="left", tz="UTC")
    n_hours = len(all_hours)

    # Base rate: events per hour (will be scaled by profiles)
    # Target: num_events over num_days
    base_rate_per_hour = config.num_events / n_hours

    rows = []

    for dept in DEPARTMENTS:
        # Get hourly weights for this department (0-23 UTC)
        weights = np.array(config.dept_hourly_weights[dept])
        # Normalize to average 1.0
        weights = weights / weights.mean()

        # Weekday/weekend modulation
        hour_weekdays = all_hours.weekday.values
        is_weekend = hour_weekdays >= 5
        day_weights = np.where(
            is_weekend,
            config.weekend_weight,
            config.weekday_weight,
        )

        # Slow upward trend
        day_index = np.arange(n_hours) / 24.0
        trend = 1.0 + config.trend_factor * day_index

        # Combine weights
        combined_weights = weights[hour_weekdays % 24] * day_weights * trend

        # Spike events (random hours with extra traffic)
        spike_mask = rng.random(n_hours) < config.spike_prob_per_day / 24
        spike_multiplier = np.where(spike_mask, rng.uniform(3, 10, n_hours), 1.0)
        combined_weights *= spike_multiplier

        # Normalize so total expected events = num_events / num_departments
        dept_target = config.num_events / len(DEPARTMENTS)
        combined_weights = combined_weights / combined_weights.sum() * dept_target / base_rate_per_hour

        # Generate events per hour using Poisson
        events_per_hour = rng.poisson(base_rate_per_hour * combined_weights)

        # Distribute events within each hour uniformly
        for hour_idx, count in enumerate(events_per_hour):
            if count > 0:
                hour_start = all_hours[hour_idx]
                # Uniform random minutes/seconds within the hour
                offsets = rng.uniform(0, 3600, count)
                for offset in offsets:
                    ts = hour_start + pd.Timedelta(seconds=offset)
                    rows.append({
                        "timestamp": ts,
                        "department": dept,
                    })

    df = pd.DataFrame(rows)

    # If we have too many/few events, subsample/oversample
    if len(df) > config.num_events:
        df = df.sample(n=config.num_events, random_state=rng.integers(0, 2**32))
    elif len(df) < config.num_events:
        # Duplicate some rows (should rarely happen)
        extra = config.num_events - len(df)
        extra_rows = df.sample(n=extra, replace=True, random_state=rng.integers(0, 2**32))
        df = pd.concat([df, extra_rows], ignore_index=True)

    # Sort by timestamp
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Add event ID (1-indexed)
    df.insert(0, "id", np.arange(1, len(df) + 1))

    return df


def assign_model_and_gpu(
    events_df: pd.DataFrame,
    config: GeneratorConfig,
    rng: Optional[np.random.Generator] = None,
) -> pd.DataFrame:
    """
    Assign model, GPU, batch_size, num_gpus to each event.
    Model choice correlates with complexity and department but is not deterministic.
    """
    from .config import MODELS, GPUS, MODEL_BY_NAME, GPU_BY_NAME

    if rng is None:
        rng = get_rng(config.seed + 1000)  # Different stream

    df = events_df.copy()
    n = len(df)

    # Model probabilities per department (complex tasks -> larger models)
    # Engineering, Research lean larger; Support, Marketing, Legal lean smaller
    dept_model_probs = {
        "Engineering": [0.10, 0.20, 0.20, 0.25, 0.25],  # larger models
        "Research": [0.05, 0.15, 0.15, 0.25, 0.40],      # largest models
        "Support": [0.40, 0.30, 0.15, 0.10, 0.05],        # smaller models
        "Marketing": [0.35, 0.30, 0.20, 0.10, 0.05],      # smaller models
        "Legal": [0.30, 0.30, 0.20, 0.15, 0.05],          # smaller models
    }

    model_names = [m.name for m in MODELS]

    # Assign models
    models = []
    for dept in df["department"]:
        probs = dept_model_probs[dept]
        models.append(rng.choice(model_names, p=probs))
    df["model_name"] = models

    # Assign GPU based on model size (larger models -> better GPUs)
    def choose_gpu(model_name: str) -> str:
        model = MODEL_BY_NAME[model_name]
        params = model.param_count_b
        if params <= 8:
            # Small models: mostly T4, some RTX4090
            return rng.choice(["T4", "RTX4090"], p=[0.7, 0.3])
        elif params <= 30:
            # Medium models: RTX4090, A100
            return rng.choice(["RTX4090", "A100"], p=[0.5, 0.5])
        else:
            # Large models: A100, H100
            return rng.choice(["A100", "H100"], p=[0.4, 0.6])

    df["gpu_model"] = df["model_name"].apply(choose_gpu)

    # Batch size (mostly 1)
    batch_probs = config.batch_size_probs
    max_batch = len(batch_probs)
    df["batch_size"] = rng.choice(
        np.arange(1, max_batch + 1),
        size=n,
        p=batch_probs,
    )

    # num_gpus_used (mostly 1, rarely 2-4 for largest model)
    def choose_num_gpus(model_name: str, batch_size: int) -> int:
        model = MODEL_BY_NAME[model_name]
        if model.param_count_b > 30 and batch_size > 1:
            # Large model with batching: sometimes multi-GPU
            return rng.choice([1, 2, 3, 4], p=config.num_gpus_probs)
        elif model.param_count_b > 30:
            return rng.choice([1, 2], p=[0.9, 0.1])
        else:
            return 1

    df["num_gpus_used"] = [
        choose_num_gpus(row["model_name"], row["batch_size"])
        for _, row in df.iterrows()
    ]

    # Assign region (with PUE from region config)
    # Weight regions by some logic - for now uniform
    region_names = [r.name for r in REGIONS]
    df["region"] = rng.choice(region_names, size=n)
    df["pue"] = df["region"].map({r.name: r.pue for r in REGIONS})

    return df


if __name__ == "__main__":
    from .config import get_config
    cfg = get_config(num_days=7, num_events=5000, seed=42)
    df = generate_timestamps(cfg)
    df = assign_model_and_gpu(df, cfg)
    print(df.head(20))
    print(f"\nShape: {df.shape}")
    print(f"\nDepartment distribution:")
    print(df["department"].value_counts())
    print(f"\nModel distribution:")
    print(df["model_name"].value_counts())
    print(f"\nGPU distribution:")
    print(df["gpu_model"].value_counts())
    print(f"\nBatch size distribution:")
    print(df["batch_size"].value_counts().sort_index())
    print(f"\nNum GPUs distribution:")
    print(df["num_gpus_used"].value_counts().sort_index())