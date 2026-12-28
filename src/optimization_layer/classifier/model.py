"""
Complexity classifier models.

Baseline: TF-IDF over prompt text + task_type + length features, logistic regression.
Final: same feature pipeline, gradient boosting (LightGBM if installed, else
HistGradientBoostingClassifier).

Labels: simple | medium | complex from prompts.csv (ground truth).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ..config import HAS_LIGHTGBM, MODELS_DIR, SEED

LABELS = ("simple", "medium", "complex")


def _make_pipeline(model: BaseEstimator) -> Pipeline:
    """Build the text + categorical + numeric feature pipeline."""
    return Pipeline(
        [
            (
                "features",
                ColumnTransformer(
                    transformers=[
                        (
                            "tfidf",
                            TfidfVectorizer(max_features=5000, ngram_range=(1, 2)),
                            "prompt",
                        ),
                        (
                            "task",
                            OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                            ["task_type"],
                        ),
                        (
                            "length",
                            LengthFeatures(),
                            ["prompt", "task_type"],
                        ),
                    ],
                    remainder="drop",
                ),
            ),
            ("clf", model),
        ]
    )


class LengthFeatures(BaseEstimator, TransformerMixin):
    """Length-based features: prompt length and word count."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = pd.DataFrame(X)
        prompt = X.iloc[:, 0].astype(str).fillna("")
        chars = prompt.str.len()
        words = prompt.str.split().str.len()
        return np.column_stack([chars.values, words.values])


class BaselineClassifier:
    """TF-IDF + logistic regression baseline."""

    def __init__(self) -> None:
        self.pipeline: Optional[Pipeline] = None
        self.model_path: Optional[Path] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "BaselineClassifier":
        model = LogisticRegression(max_iter=2000, random_state=SEED)
        self.pipeline = _make_pipeline(model)
        self.pipeline.fit(X, y)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.pipeline is None:
            raise ValueError("BaselineClassifier not fitted yet.")
        return self.pipeline.predict(X)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if self.pipeline is None:
            raise ValueError("BaselineClassifier not fitted yet.")
        return self.pipeline.predict_proba(X)

    def save(self, path: Path) -> None:
        if self.pipeline is None:
            raise ValueError("Nothing to save: not fitted.")
        joblib.dump(self.pipeline, path)

    def load(self, path: Path) -> "BaselineClassifier":
        self.pipeline = joblib.load(path)
        return self


class FinalClassifier:
    """Gradient boosting on TF-IDF + length features."""

    def __init__(self) -> None:
        self.pipeline: Optional[Pipeline] = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "FinalClassifier":
        if HAS_LIGHTGBM:
            model: BaseEstimator = LGBMClassifier(
                n_estimators=300,
                learning_rate=0.05,
                num_leaves=31,
                random_state=SEED,
                n_jobs=-1,
                verbosity=-1,
            )
        else:
            from sklearn.ensemble import HistGradientBoostingClassifier

            model = HistGradientBoostingClassifier(
                max_iter=300,
                learning_rate=0.05,
                max_depth=None,
                random_state=SEED,
            )
        self.pipeline = _make_pipeline(model)
        self.pipeline.fit(X, y)
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if self.pipeline is None:
            raise ValueError("FinalClassifier not fitted yet.")
        return self.pipeline.predict(X)

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        if self.pipeline is None:
            raise ValueError("FinalClassifier not fitted yet.")
        return self.pipeline.predict_proba(X)

    def save(self, path: Path) -> None:
        if self.pipeline is None:
            raise ValueError("Nothing to save: not fitted.")
        joblib.dump(self.pipeline, path)

    def load(self, path: Path) -> "FinalClassifier":
        self.pipeline = joblib.load(path)
        return self


def build_training_frame(
    events: pd.DataFrame, prompts: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.Series]:
    """Join events with prompts to produce (X, y) for training.

    X contains prompt text and task_type; y is complexity.
    Only rows present in both events and prompts are kept.
    """
    df = events.merge(prompts, left_on="id", right_on="event_id", how="inner")
    X = df[["prompt", "task_type"]].copy()
    y = df["complexity"].astype(str).str.lower()
    return X, y
