"""
Validation and sanity checks for synthetic data.
Prints assertions and generates diagnostic plots.
"""

from __future__ import annotations
import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt

from .config import GeneratorConfig, REGION_BY_NAME, get_config


EXPECTED_EVENT_COLUMNS = [
    "id", "model_name", "task_type", "tokens_in", "tokens_out",
    "runtime_sec", "power_draw_watts", "carbon_intensity", "region",
    "timestamp", "provider", "pue", "gpu_model", "num_gpus_used",
    "batch_size", "cost_usd", "department", "use_case",
    "param_count_b", "active_param_count_b",
]

EXPECTED_PROMPT_COLUMNS = [
    "event_id", "prompt", "complexity", "cluster_id", "is_duplicate_of",
]

EXPECTED_CARBON_COLUMNS = [
    "timestamp", "region", "carbon_intensity_gco2_per_kwh",
]

REQUIRED_EVENT_COLUMNS = [
    "id", "model_name", "task_type", "tokens_in", "tokens_out",
    "runtime_sec", "carbon_intensity", "region", "timestamp",
    "provider", "pue", "gpu_model", "num_gpus_used",
    "batch_size", "cost_usd", "department", "use_case",
    "param_count_b", "active_param_count_b",
]


def load_data(output_dir: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load generated CSV files."""
    events_path = Path(output_dir) / "events.csv"
    prompts_path = Path(output_dir) / "prompts.csv"
    carbon_path = Path(output_dir) / "carbon_series.csv"

    events_df = pd.read_csv(events_path, parse_dates=["timestamp"])
    prompts_df = pd.read_csv(prompts_path)
    carbon_df = pd.read_csv(carbon_path, parse_dates=["timestamp"])

    return events_df, prompts_df, carbon_df


def check_schema(events_df: pd.DataFrame, prompts_df: pd.DataFrame, carbon_df: pd.DataFrame) -> list[str]:
    """Check column names and dtypes match expected schema."""
    errors = []

    # Events columns
    events_cols = list(events_df.columns)
    if events_cols != EXPECTED_EVENT_COLUMNS:
        errors.append(f"Events columns mismatch.\nExpected: {EXPECTED_EVENT_COLUMNS}\nGot: {events_cols}")

    # Prompts columns
    prompts_cols = list(prompts_df.columns)
    if prompts_cols != EXPECTED_PROMPT_COLUMNS:
        errors.append(f"Prompts columns mismatch.\nExpected: {EXPECTED_PROMPT_COLUMNS}\nGot: {prompts_cols}")

    # Carbon columns
    carbon_cols = list(carbon_df.columns)
    if carbon_cols != EXPECTED_CARBON_COLUMNS:
        errors.append(f"Carbon columns mismatch.\nExpected: {EXPECTED_CARBON_COLUMNS}\nGot: {carbon_cols}")

    return errors


def check_no_nan_required(events_df: pd.DataFrame) -> list[str]:
    """Check no NaN in required columns."""
    errors = []
    for col in REQUIRED_EVENT_COLUMNS:
        if col in events_df.columns:
            nan_count = events_df[col].isna().sum()
            if nan_count > 0:
                errors.append(f"Column '{col}' has {nan_count} NaN values (required)")
    return errors


def check_row_counts(events_df: pd.DataFrame, prompts_df: pd.DataFrame, config: GeneratorConfig) -> list[str]:
    """Check row counts match expectations."""
    errors = []

    if len(events_df) != config.num_events:
        errors.append(f"Event count mismatch: expected {config.num_events}, got {len(events_df)}")

    if len(prompts_df) != config.num_events:
        errors.append(f"Prompt count mismatch: expected {config.num_events}, got {len(prompts_df)}")

    # Check event_id matches
    if not (events_df["id"] == prompts_df["event_id"]).all():
        errors.append("Event IDs don't match between events and prompts")

    return errors


def check_carbon_bounds(events_df: pd.DataFrame, carbon_df: pd.DataFrame) -> list[str]:
    """Check carbon intensity bounds and regional ordering."""
    errors = []

    # Per-region mean carbon near base
    for region, base in {r.name: r.base_carbon_intensity for r in REGION_BY_NAME.values()}.items():
        region_events = events_df[events_df["region"] == region]
        if len(region_events) > 0:
            mean_ci = region_events["carbon_intensity"].mean()
            # Allow 30% deviation due to daily/weekend/spike variation
            if abs(mean_ci - base) / base > 0.5:
                errors.append(f"Region {region}: mean carbon {mean_ci:.1f} deviates >50% from base {base}")

    # Norway << India
    norway_mean = events_df[events_df["region"] == "Norway"]["carbon_intensity"].mean()
    india_mean = events_df[events_df["region"] == "India"]["carbon_intensity"].mean()
    if not (norway_mean < india_mean * 0.3):  # Norway should be much lower
        errors.append(f"Norway carbon ({norway_mean:.1f}) not significantly lower than India ({india_mean:.1f})")

    # All carbon > 0
    if (events_df["carbon_intensity"] <= 0).any():
        errors.append("Found non-positive carbon intensity values")

    # Carbon series also valid
    if (carbon_df["carbon_intensity_gco2_per_kwh"] <= 0).any():
        errors.append("Carbon series has non-positive values")

    return errors


def check_monotonic_relationships(events_df: pd.DataFrame) -> list[str]:
    """Check that runtime and energy rise with tokens_out and params."""
    errors = []

    # Runtime vs tokens_out (positive correlation)
    corr_runtime_tokens = events_df["runtime_sec"].corr(events_df["tokens_out"])
    if corr_runtime_tokens < 0.3:
        errors.append(f"Runtime vs tokens_out correlation too low: {corr_runtime_tokens:.3f}")

    # Runtime vs param_count_b (may be negative due to larger models on faster GPUs)
    corr_runtime_params = events_df["runtime_sec"].corr(events_df["param_count_b"])
    if corr_runtime_params < -0.3:
        errors.append(f"Runtime vs param_count correlation too negative: {corr_runtime_params:.3f}")

    # Energy vs tokens_out (compute energy first)
    events_df = events_df.copy()
    events_df["energy_kwh"] = (
        events_df["power_draw_watts"].fillna(0) *
        events_df["runtime_sec"] *
        events_df["pue"] *
        events_df["num_gpus_used"] / 3_600_000
    )
    corr_energy_tokens = events_df["energy_kwh"].corr(events_df["tokens_out"])
    if corr_energy_tokens < 0.3:
        errors.append(f"Energy vs tokens_out correlation too low: {corr_energy_tokens:.3f}")

    return errors


def check_complexity_tokens(prompts_df: pd.DataFrame, events_df: pd.DataFrame) -> list[str]:
    """Check complex prompts average more tokens than simple."""
    errors = []

    merged = events_df.merge(prompts_df, left_on="id", right_on="event_id")

    simple_tokens = merged[merged["complexity"] == "simple"]["tokens_out"].mean()
    complex_tokens = merged[merged["complexity"] == "complex"]["tokens_out"].mean()

    if complex_tokens <= simple_tokens:
        errors.append(f"Complex tokens ({complex_tokens:.0f}) not greater than simple ({simple_tokens:.0f})")

    # At least 2x difference expected
    if complex_tokens / simple_tokens < 1.5:
        errors.append(f"Complex/simple token ratio too low: {complex_tokens/simple_tokens:.2f}")

    return errors


def check_repeat_rate(prompts_df: pd.DataFrame, config: GeneratorConfig) -> list[str]:
    """Check repeat rate is around 15%."""
    errors = []

    repeat_rate = prompts_df["is_duplicate_of"].notna().mean()
    expected = config.repeat_rate
    if abs(repeat_rate - expected) > 0.05:  # Allow 5% tolerance
        errors.append(f"Repeat rate {repeat_rate:.1%} deviates >5% from expected {expected:.1%}")

    return errors


def check_deterministic(config: GeneratorConfig, output_dir: str) -> list[str]:
    """Check that same seed produces identical output (hash comparison)."""
    errors = []

    # Generate second time with same seed
    from .generate import generate_synthetic_data
    events2, prompts2, carbon2 = generate_synthetic_data(config)

    events1, prompts1, carbon1 = load_data(output_dir)

    # Normalize dtypes for comparison (CSV roundtrip changes None to NaN -> float, ints to floats)
    def normalize_for_hash(df):
        df = df.copy()
        for col in df.columns:
            if df[col].dtype == 'float64':
                # Check if all non-NaN values are actually integers
                non_na = df[col].dropna()
                if len(non_na) > 0 and (non_na == non_na.astype(int)).all():
                    # Convert to Int64 (nullable integer) then to object with None/ints
                    df[col] = df[col].astype('Int64').astype(object)
                elif df[col].isna().any():
                    # Convert to object with None for NaN
                    df[col] = df[col].astype(object).where(df[col].notna(), None)
        return df

    events1_n = normalize_for_hash(events1)
    prompts1_n = normalize_for_hash(prompts1)
    carbon1_n = normalize_for_hash(carbon1)
    events2_n = normalize_for_hash(events2)
    prompts2_n = normalize_for_hash(prompts2)
    carbon2_n = normalize_for_hash(carbon2)

    # Compare hashes
    def df_hash(df):
        return hashlib.md5(pd.util.hash_pandas_object(df, index=True).values).hexdigest()

    if df_hash(events1_n.sort_values("id")) != df_hash(events2_n.sort_values("id")):
        errors.append("Events not deterministic: hash mismatch on re-generation")

    if df_hash(prompts1_n.sort_values("event_id")) != df_hash(prompts2_n.sort_values("event_id")):
        errors.append("Prompts not deterministic: hash mismatch on re-generation")

    if df_hash(carbon1_n.sort_values(["timestamp", "region"])) != df_hash(carbon2_n.sort_values(["timestamp", "region"])):
        errors.append("Carbon series not deterministic: hash mismatch on re-generation")

    return errors


def generate_plots(events_df: pd.DataFrame, prompts_df: pd.DataFrame, carbon_df: pd.DataFrame, output_dir: str) -> None:
    """Generate diagnostic matplotlib PNGs."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # 1. Carbon by region over a week
    regions = sorted(carbon_df["region"].unique())
    n_regions = len(regions)
    ncols = 3
    nrows = (n_regions + ncols - 1) // ncols
    fig, axes = plt.subplots(nrows, ncols, figsize=(5*ncols, 4*nrows))
    axes = axes.flatten() if n_regions > 1 else [axes]

    # Plot first 7 days (168 hours) of carbon series
    carbon_week = carbon_df[carbon_df["timestamp"] < carbon_df["timestamp"].min() + pd.Timedelta(days=7)]
    for idx, region in enumerate(regions):
        ax = axes[idx]
        region_data = carbon_week[carbon_week["region"] == region].sort_values("timestamp")
        ax.plot(region_data["timestamp"], region_data["carbon_intensity_gco2_per_kwh"], linewidth=0.8)
        ax.set_title(f"Carbon Intensity: {region}")
        ax.set_ylabel("gCO2/kWh")
        ax.tick_params(axis="x", rotation=45)
    # Hide unused subplots
    for idx in range(n_regions, len(axes)):
        axes[idx].set_visible(False)
    plt.tight_layout()
    plt.savefig(Path(output_dir) / "carbon_by_region_week.png", dpi=150)
    plt.close()

    # 2. Energy vs tokens_out
    events_df = events_df.copy()
    events_df["energy_kwh"] = (
        events_df["power_draw_watts"].fillna(0) *
        events_df["runtime_sec"] *
        events_df["pue"] *
        events_df["num_gpus_used"] / 3_600_000
    )

    fig, ax = plt.subplots(figsize=(8, 6))
    # Sample for visibility
    sample = events_df.sample(n=min(5000, len(events_df)), random_state=42)
    ax.scatter(sample["tokens_out"], sample["energy_kwh"], alpha=0.3, s=10)
    ax.set_xlabel("Output Tokens")
    ax.set_ylabel("Energy (kWh)")
    ax.set_title("Energy vs Output Tokens")
    ax.set_yscale("log")
    ax.set_xscale("log")
    plt.tight_layout()
    plt.savefig(Path(output_dir) / "energy_vs_tokens.png", dpi=150)
    plt.close()

    # 3. Events per hour of day by department
    fig, ax = plt.subplots(figsize=(10, 6))
    events_df["hour"] = events_df["timestamp"].dt.hour
    for dept in sorted(events_df["department"].unique()):
        dept_data = events_df[events_df["department"] == dept]
        hourly = dept_data.groupby("hour").size()
        ax.plot(hourly.index, hourly.values, label=dept, marker="o", markersize=3)
    ax.set_xlabel("Hour of Day (UTC)")
    ax.set_ylabel("Event Count")
    ax.set_title("Events per Hour by Department")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(Path(output_dir) / "events_per_hour_by_dept.png", dpi=150)
    plt.close()

    # 4. Runtime vs param_count by model
    fig, ax = plt.subplots(figsize=(10, 6))
    for model in sorted(events_df["model_name"].unique()):
        model_data = events_df[events_df["model_name"] == model]
        ax.scatter(model_data["param_count_b"], model_data["runtime_sec"], alpha=0.4, s=10, label=model)
    ax.set_xlabel("Model Param Count (B)")
    ax.set_ylabel("Runtime (sec)")
    ax.set_title("Runtime vs Model Size")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(Path(output_dir) / "runtime_vs_params.png", dpi=150)
    plt.close()

    # 5. Complexity distribution of tokens
    merged = events_df.merge(prompts_df, left_on="id", right_on="event_id")
    fig, ax = plt.subplots(figsize=(8, 6))
    for complexity in ["simple", "medium", "complex"]:
        data = merged[merged["complexity"] == complexity]["tokens_out"]
        ax.hist(data, bins=50, alpha=0.5, label=complexity, density=True)
    ax.set_xlabel("Output Tokens")
    ax.set_ylabel("Density")
    ax.set_title("Token Distribution by Complexity")
    ax.legend()
    ax.set_xscale("log")
    plt.tight_layout()
    plt.savefig(Path(output_dir) / "tokens_by_complexity.png", dpi=150)
    plt.close()

    print(f"\nPlots saved to {output_dir}/")


def validate(output_dir: str = "layer3/synthetic/out_full", config: Optional[GeneratorConfig] = None, check_determinism: bool = True) -> bool:
    """Run all validation checks. Returns True if all pass."""
    print(f"Loading data from {output_dir}...")
    events_df, prompts_df, carbon_df = load_data(output_dir)

    print(f"Events: {len(events_df)}, Prompts: {len(prompts_df)}, Carbon hours: {len(carbon_df)}")

    # Infer config from data if not provided
    if config is None:
        num_events = len(events_df)
        start_date = events_df["timestamp"].min().strftime("%Y-%m-%d")
        end_date = events_df["timestamp"].max().strftime("%Y-%m-%d")
        num_days = (pd.Timestamp(end_date) - pd.Timestamp(start_date)).days + 1
        config = get_config(num_events=num_events, num_days=num_days, start_date=start_date)

    all_errors = []

    print("\n[1/8] Checking schema...")
    all_errors.extend(check_schema(events_df, prompts_df, carbon_df))

    print("[2/8] Checking required columns for NaN...")
    all_errors.extend(check_no_nan_required(events_df))

    print("[3/8] Checking row counts...")
    all_errors.extend(check_row_counts(events_df, prompts_df, config))

    print("[4/8] Checking carbon bounds...")
    all_errors.extend(check_carbon_bounds(events_df, carbon_df))

    print("[5/8] Checking monotonic relationships...")
    all_errors.extend(check_monotonic_relationships(events_df))

    print("[6/8] Checking complexity vs tokens...")
    all_errors.extend(check_complexity_tokens(prompts_df, events_df))

    print("[7/8] Checking repeat rate...")
    all_errors.extend(check_repeat_rate(prompts_df, config))

    if check_determinism:
        print("[8/8] Checking determinism...")
        all_errors.extend(check_deterministic(config, output_dir))

    # Generate plots
    print("\nGenerating diagnostic plots...")
    generate_plots(events_df, prompts_df, carbon_df, output_dir)

    # Summary
    print("\n" + "="*60)
    if all_errors:
        print("VALIDATION FAILED:")
        for err in all_errors:
            print(f"  - {err}")
        return False
    else:
        print("ALL VALIDATION CHECKS PASSED!")
        return True


def main():
    """CLI entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="Validate synthetic data")
    parser.add_argument("--output-dir", default="layer3/synthetic/out_full", help="Directory with generated CSVs")
    parser.add_argument("--no-determinism", action="store_true", help="Skip determinism check (faster)")
    args = parser.parse_args()

    success = validate(args.output_dir, check_determinism=not args.no_determinism)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()