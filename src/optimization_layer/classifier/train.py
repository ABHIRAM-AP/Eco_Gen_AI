"""
Train the complexity classifier (baseline + final) and persist artifacts.
"""

from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Tuple

import pandas as pd

from ..common.data import load_events, load_prompts
from ..common.splits import split_events_by_time
from ..config import MODELS_DIR, SEED
from .model import BaselineClassifier, FinalClassifier, build_training_frame


def _data_hash(df: pd.DataFrame) -> str:
    return hashlib.sha256(
        df.astype(str).to_csv(index=False).encode("utf-8")
    ).hexdigest()[:16]


def train_classifier(
    events: pd.DataFrame,
    prompts: pd.DataFrame,
    output_dir: Path | None = None,
) -> Tuple[BaselineClassifier, FinalClassifier, dict]:
    """Train baseline + final classifier on the time-based train split.

    Returns (baseline, final, metadata). Artifacts are saved to output_dir
    (defaults to <layer>/models) with a JSON metadata file.
    """
    output_dir = output_dir or MODELS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    train_df, _, _ = split_events_by_time(events)
    X_train, y_train = build_training_frame(train_df, prompts)

    baseline = BaselineClassifier().fit(X_train, y_train)
    final = FinalClassifier().fit(X_train, y_train)

    baseline_path = output_dir / "classifier_baseline.joblib"
    final_path = output_dir / "classifier_final.joblib"
    baseline.save(baseline_path)
    final.save(final_path)

    metadata = {
        "component": "classifier",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "train_rows": int(len(X_train)),
        "data_hash": _data_hash(train_df),
        "artifacts": {
            "baseline": str(baseline_path),
            "final": str(final_path),
        },
    }
    with (output_dir / "classifier_metadata.json").open("w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return baseline, final, metadata


def load_classifiers(
    output_dir: Path | None = None,
) -> Tuple[BaselineClassifier, FinalClassifier]:
    """Load persisted baseline + final classifier artifacts."""
    output_dir = output_dir or MODELS_DIR
    baseline = BaselineClassifier().load(output_dir / "classifier_baseline.joblib")
    final = FinalClassifier().load(output_dir / "classifier_final.joblib")
    return baseline, final
