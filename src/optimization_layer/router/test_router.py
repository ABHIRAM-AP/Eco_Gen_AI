"""Small test suite for the Layer 3 router."""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

# Ensure project root is on sys.path so `src.*` imports resolve.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import pytest  # noqa: E402

from src.optimization_layer.router.router import (  # noqa: E402
    DEFAULT_MODEL_PATH,
    MODELS,
    RouterRequest,
    capable_models,
    route,
)
from src.policy_filter.policy import Policy  # noqa: E402


def test_capable_models_light_task():
    assert set(capable_models("chat", 100)) == set(MODELS)


def test_capable_models_heavy_task():
    assert capable_models("code", 100) == ["gemini-2.0-flash", "mixtral:8x7b"]


def test_capable_models_large_tokens():
    assert set(capable_models("chat", 3000)) == {"gemini-2.0-flash", "mixtral:8x7b"}


def test_route_returns_full_response():
    r = route(RouterRequest(task_type="chat", tokens_in=100, urgent=True))
    assert r.model in MODELS
    assert r.region
    assert r.time
    assert r.latency_sec >= 0
    assert r.energy_Wh >= 0
    assert r.co2_g >= 0


def test_route_policy_excludes_default():
    policy = Policy()
    policy.row_filters.exclude_models = ["gemini-2.0-flash"]
    with patch("src.optimization_layer.router.router.load_policy", return_value=policy):
        r = route(RouterRequest(task_type="chat", tokens_in=100, urgent=True))
    assert r.model != "gemini-2.0-flash"


def test_route_max_latency_fallback():
    r = route(RouterRequest(task_type="chat", tokens_in=100, max_latency_sec=0.0001))
    assert r.model == "gemini-2.0-flash"
    assert r.region == "UK"
    assert r.reason == "no candidate qualified; fell back to default"
    assert r.saving_vs_default_g == 0.0


def test_route_missing_model_raises(tmp_path, monkeypatch):
    import src.optimization_layer.router.router as router_mod

    monkeypatch.setattr(router_mod, "DEFAULT_MODEL_PATH", tmp_path / "nope.joblib")
    with pytest.raises(FileNotFoundError):
        router_mod._load_payload()
