"""
CLI entry point for synthetic data generation.
Outputs: events.csv, prompts.csv, carbon_series.csv
Optional: --to-db PATH to insert into SQLite database.
"""

from __future__ import annotations
import argparse
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Optional

import pandas as pd
import numpy as np

from .config import GeneratorConfig, get_config, get_rng
from .carbon import generate_carbon_series
from .traffic import generate_timestamps, assign_model_and_gpu
from .prompts import generate_prompts
from .simulator import simulate_all_events


def generate_synthetic_data(config: GeneratorConfig) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate all synthetic data. Returns (events_df, prompts_df, carbon_df)."""
    rng = get_rng(config.seed)

    print(f"Generating {config.num_events} events over {config.num_days} days...")
    print(f"Seed: {config.seed}")
    print(f"Start date: {config.start_date}")

    # 1. Carbon series (hourly, all regions)
    print("\n[1/5] Generating carbon intensity series...")
    carbon_df = generate_carbon_series(config, rng=np.random.default_rng(rng.integers(0, 2**32)))
    print(f"    Generated {len(carbon_df)} hourly readings across {carbon_df['region'].nunique()} regions")

    # 2. Event timestamps with department
    print("\n[2/5] Generating event timestamps...")
    events_df = generate_timestamps(config, rng=np.random.default_rng(rng.integers(0, 2**32)))
    print(f"    Generated {len(events_df)} events")

    # 3. Assign models and GPUs
    print("\n[3/5] Assigning models and GPUs...")
    events_df = assign_model_and_gpu(events_df, config, rng=np.random.default_rng(rng.integers(0, 2**32)))
    print(f"    Model distribution:")
    for model, count in events_df["model_name"].value_counts().items():
        print(f"      {model}: {count}")

    # 4. Generate prompts
    print("\n[4/5] Generating prompts...")
    prompts_df = generate_prompts(events_df, config, rng=np.random.default_rng(rng.integers(0, 2**32)))
    print(f"    Generated {len(prompts_df)} prompts")
    print(f"    Duplicate rate: {prompts_df['is_duplicate_of'].notna().mean():.1%}")

    # 5. Simulate physics
    print("\n[5/5] Running physics simulation...")
    events_df = simulate_all_events(events_df, prompts_df, carbon_df, config, rng=np.random.default_rng(rng.integers(0, 2**32)))
    print(f"    Simulation complete")

    return events_df, prompts_df, carbon_df


def save_csvs(
    events_df: pd.DataFrame,
    prompts_df: pd.DataFrame,
    carbon_df: pd.DataFrame,
    output_dir: str,
) -> None:
    """Save DataFrames to CSV files."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    events_path = Path(output_dir) / "events.csv"
    prompts_path = Path(output_dir) / "prompts.csv"
    carbon_path = Path(output_dir) / "carbon_series.csv"

    events_df.to_csv(events_path, index=False)
    prompts_df.to_csv(prompts_path, index=False)
    carbon_df.to_csv(carbon_path, index=False)

    print(f"\nSaved:")
    print(f"  Events:      {events_path} ({len(events_df)} rows)")
    print(f"  Prompts:     {prompts_path} ({len(prompts_df)} rows)")
    print(f"  Carbon:      {carbon_path} ({len(carbon_df)} rows)")


def insert_into_db(
    events_df: pd.DataFrame,
    db_path: str,
    confirm: bool = False,
) -> None:
    """Insert events into SQLite database with transaction and backup."""
    db_path = Path(db_path).resolve()

    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")

    if not confirm:
        raise ValueError("Must pass --confirm to insert into database")

    # Create backup
    backup_path = db_path.with_suffix(db_path.suffix + ".backup")
    print(f"Creating backup: {backup_path}")
    shutil.copy2(db_path, backup_path)

    # Connect and insert
    conn = sqlite3.connect(db_path)
    try:
        # Begin transaction
        conn.execute("BEGIN TRANSACTION")

        # Prepare columns (exclude id since it's auto-increment in DB)
        cols = [c for c in events_df.columns if c != "id"]
        placeholders = ", ".join(["?"] * len(cols))
        col_names = ", ".join(cols)

        insert_sql = f"INSERT INTO inference_events ({col_names}) VALUES ({placeholders})"

        # Convert DataFrame to list of tuples (convert Timestamps to ISO strings)
        df_to_insert = events_df[cols].copy()
        if "timestamp" in df_to_insert.columns:
            df_to_insert["timestamp"] = df_to_insert["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S.%f")
        data = df_to_insert.where(pd.notnull(df_to_insert), None).values.tolist()

        # Batch insert
        batch_size = 1000
        for i in range(0, len(data), batch_size):
            batch = data[i:i+batch_size]
            conn.executemany(insert_sql, batch)
            if (i // batch_size + 1) % 10 == 0:
                print(f"  Inserted {min(i+batch_size, len(data))}/{len(data)} rows...")

        conn.commit()
        print(f"Successfully inserted {len(data)} events into {db_path}")

    except Exception as e:
        conn.rollback()
        print(f"Error: {e}. Rolling back. Backup preserved at {backup_path}")
        raise
    finally:
        conn.close()


def main(
    events: int = 50000,
    days: int = 90,
    seed: int = 42,
    start_date: str = "2026-09-14",
    output_dir: str = "layer3/synthetic/out_full",
    to_db: Optional[str] = None,
    confirm: bool = False,
    prompt_pool: Optional[str] = None,
) -> None:
    """Main CLI entry point."""
    config = get_config(
        num_events=events,
        num_days=days,
        seed=seed,
        start_date=start_date,
        output_dir=output_dir,
    )

    events_df, prompts_df, carbon_df = generate_synthetic_data(config)

    save_csvs(events_df, prompts_df, carbon_df, output_dir)

    if to_db:
        print(f"\nInserting into database: {to_db}")
        insert_into_db(events_df, to_db, confirm=confirm)

    print("\nDone!")


def cli() -> None:
    """Command-line interface."""
    parser = argparse.ArgumentParser(
        description="Generate synthetic inference events for EcoGen-AI Layer 3",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    parser.add_argument("--events", type=int, default=50000, help="Number of events to generate")
    parser.add_argument("--days", type=int, default=90, help="Number of days to span")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument("--start-date", type=str, default="2026-09-14", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--output-dir", type=str, default="layer3/synthetic/out_full", help="Output directory for CSV files")
    parser.add_argument("--to-db", type=str, default=None, help="SQLite database path to insert events into")
    parser.add_argument("--confirm", action="store_true", help="Confirm database insertion (required with --to-db)")
    parser.add_argument("--prompt-pool", type=str, default=None, help="Path to external prompt pool CSV")

    args = parser.parse_args()

    if args.to_db and not args.confirm:
        parser.error("--confirm is required when using --to-db")

    main(
        events=args.events,
        days=args.days,
        seed=args.seed,
        start_date=args.start_date,
        output_dir=args.output_dir,
        to_db=args.to_db,
        confirm=args.confirm,
        prompt_pool=args.prompt_pool,
    )


if __name__ == "__main__":
    cli()