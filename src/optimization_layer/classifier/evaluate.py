"""
Evaluate the complexity classifier on the time-based test split.

Reports accuracy, macro-F1, and confusion matrix for baseline vs final.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

from ..common.data import load_events, load_prompts
from ..common.splits import split_events_by_time
from .model import BaselineClassifier, FinalClassifier, build_training_frame


def evaluate_classifier(
    events: pd.DataFrame,
    prompts: pd.DataFrame,
    baseline: BaselineClassifier | None = None,
    final: FinalClassifier | None = None,
) -> dict:
    """Evaluate baseline and final classifiers on the test split.

    Returns a metrics dict with accuracy/macro-F1/confusion matrix per model.
    """
    _, _, test_df = split_events_by_time(events)
    X_test, y_test = build_training_frame(test_df, prompts)

    results: dict = {}

    for name, clf in (("baseline", baseline), ("final", final)):
        if clf is None:
            continue
        y_pred = clf.predict(X_test)
        results[name] = {
            "accuracy": float(accuracy_score(y_test, y_pred)),
            "macro_f1": float(f1_score(y_test, y_pred, average="macro")),
            "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
            "labels": ["complex", "medium", "simple"],
        }

    return results


def beats_baseline(results: dict) -> bool:
    """True if final beats baseline on macro-F1."""
    base = results.get("baseline", {})
    fin = results.get("final", {})
    if not base or not fin:
        return False
    return fin["macro_f1"] >= base["macro_f1"]
