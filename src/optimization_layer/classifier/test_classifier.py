"""
Tests for the complexity classifier.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..common.data import load_events, load_prompts
from ..common.splits import assert_no_leakage, split_events_by_time
from .evaluate import beats_baseline, evaluate_classifier
from .model import BaselineClassifier, FinalClassifier, build_training_frame
from .train import train_classifier


def test_training_frame_has_columns():
    events = load_events()
    prompts = load_prompts()
    X, y = build_training_frame(events, prompts)
    assert set(X.columns) == {"prompt", "task_type"}
    assert set(y.unique()) <= {"simple", "medium", "complex"}
    assert len(X) == len(y)


def test_time_split_no_leakage():
    events = load_events()
    train, val, test = split_events_by_time(events)
    assert_no_leakage(train, val, test)
    assert len(train) + len(val) + len(test) == len(events)


def test_final_beats_baseline(tmp_path: Path):
    events = load_events()
    prompts = load_prompts()
    baseline, final, _ = train_classifier(events, prompts, output_dir=tmp_path)
    results = evaluate_classifier(events, prompts, baseline=baseline, final=final)
    assert "baseline" in results and "final" in results
    assert beats_baseline(results)
    for m in ("baseline", "final"):
        assert 0 <= results[m]["accuracy"] <= 1
        assert 0 <= results[m]["macro_f1"] <= 1


def test_classify_single():
    events = load_events()
    prompts = load_prompts()
    baseline, final, _ = train_classifier(events, prompts)
    from .infer import classify

    label, conf = classify("Explain quantum computing in one sentence", "chat")
    assert label in ("simple", "medium", "complex")
    assert 0 <= conf <= 1
