"""
Inference helpers for the complexity classifier.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import pandas as pd

from ..config import MODELS_DIR
from .model import BaselineClassifier, FinalClassifier


def load_final(output_dir: Path | None = None) -> FinalClassifier:
    output_dir = output_dir or MODELS_DIR
    return FinalClassifier().load(output_dir / "classifier_final.joblib")


def classify(
    prompt: str,
    task_type: str = "chat",
    output_dir: Path | None = None,
) -> Tuple[str, float]:
    """Classify a single prompt.

    Returns (complexity_label, confidence) using the final model.
    """
    clf = load_final(output_dir)
    X = pd.DataFrame([{"prompt": prompt, "task_type": task_type}])
    label = clf.predict(X)[0]
    proba = clf.predict_proba(X)[0]
    confidence = float(proba.max())
    return str(label), confidence


def classify_batch(
    df: pd.DataFrame,
    output_dir: Path | None = None,
) -> list[str]:
    """Classify a DataFrame with prompt/task_type columns."""
    clf = load_final(output_dir)
    X = df[["prompt", "task_type"]].copy()
    return [str(v) for v in clf.predict(X)]
