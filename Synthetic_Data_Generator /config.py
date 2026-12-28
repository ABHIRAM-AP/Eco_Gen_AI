"""
Configuration for Layer 3 Synthetic Data Generator.
All defaults are defined here and can be overridden via CLI flags.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import numpy as np


@dataclass(frozen=True)
class ModelConfig:
    """Configuration for a single model."""
    name: str
    provider: str
    param_count_b: float
    active_param_count_b: float
    cost_per_million_in: float  # USD per 1M input tokens
    cost_per_million_out: float  # USD per 1M output tokens
    tokens_per_sec_ref: float  # throughput on reference GPU (T4 baseline)


@dataclass(frozen=True)
class GPUConfig:
    """Configuration for a single GPU type."""
    name: str
    load_watts: float  # power draw under load (Watts)
    speed_multiplier: float  # relative to T4 baseline
    cost_per_hour: float  # USD/hr for cloud GPU rental


@dataclass(frozen=True)
class RegionConfig:
    """Configuration for a region."""
    name: str
    base_carbon_intensity: float  # gCO2/kWh base level
    pue: float = 1.2


# ---------------------------------------------------------------------------
# Model Definitions (from spec + repo MODEL_PARAM_MAP)
# ---------------------------------------------------------------------------
MODELS: tuple[ModelConfig, ...] = (
    ModelConfig(
        name="gemini-2.0-flash",
        provider="gemini",
        param_count_b=30.0,
        active_param_count_b=30.0,
        cost_per_million_in=0.10,
        cost_per_million_out=0.40,
        tokens_per_sec_ref=150.0,
    ),
    ModelConfig(
        name="llama3.2:3b",
        provider="ollama",
        param_count_b=3.0,
        active_param_count_b=3.0,
        cost_per_million_in=0.0,
        cost_per_million_out=0.0,
        tokens_per_sec_ref=120.0,
    ),
    ModelConfig(
        name="mistral:7b",
        provider="ollama",
        param_count_b=7.0,
        active_param_count_b=7.0,
        cost_per_million_in=0.0,
        cost_per_million_out=0.0,
        tokens_per_sec_ref=70.0,
    ),
    ModelConfig(
        name="llama3.1:8b",
        provider="ollama",
        param_count_b=8.0,
        active_param_count_b=8.0,
        cost_per_million_in=0.0,
        cost_per_million_out=0.0,
        tokens_per_sec_ref=65.0,
    ),
    ModelConfig(
        name="mixtral:8x7b",
        provider="ollama",
        param_count_b=47.0,
        active_param_count_b=13.0,
        cost_per_million_in=0.0,
        cost_per_million_out=0.0,
        tokens_per_sec_ref=35.0,
    ),
)

MODEL_BY_NAME = {m.name: m for m in MODELS}


# ---------------------------------------------------------------------------
# GPU Definitions (from spec)
# ---------------------------------------------------------------------------
GPUS: tuple[GPUConfig, ...] = (
    GPUConfig(name="T4", load_watts=70.0, speed_multiplier=0.6, cost_per_hour=0.35),
    GPUConfig(name="RTX4090", load_watts=380.0, speed_multiplier=1.4, cost_per_hour=0.70),
    GPUConfig(name="A100", load_watts=330.0, speed_multiplier=2.0, cost_per_hour=2.50),
    GPUConfig(name="H100", load_watts=600.0, speed_multiplier=3.5, cost_per_hour=4.00),
)

GPU_BY_NAME = {g.name: g for g in GPUS}


# ---------------------------------------------------------------------------
# Region Definitions (from spec)
# ---------------------------------------------------------------------------
REGIONS: tuple[RegionConfig, ...] = (
    RegionConfig(name="UK", base_carbon_intensity=200.0, pue=1.15),
    RegionConfig(name="India", base_carbon_intensity=650.0, pue=1.40),
    RegionConfig(name="Germany", base_carbon_intensity=380.0, pue=1.25),
    RegionConfig(name="US-West", base_carbon_intensity=250.0, pue=1.10),
    RegionConfig(name="Norway", base_carbon_intensity=30.0, pue=1.05),
)

REGION_BY_NAME = {r.name: r for r in REGIONS}


# ---------------------------------------------------------------------------
# Departments & Use Cases
# ---------------------------------------------------------------------------
DEPARTMENTS = ("Engineering", "Support", "Marketing", "Legal", "Research")

TASK_TYPES = ("chat", "summarization", "code", "extraction", "reasoning", "translation")

# use_case templates (will be prefixed with "syn_")
USE_CASES = (
    "syn_customer_support",
    "syn_code_review",
    "syn_document_summary",
    "syn_legal_review",
    "syn_research_analysis",
    "syn_marketing_copy",
    "syn_translation",
    "syn_data_extraction",
    "syn_reasoning_task",
    "syn_chatbot",
)

# Complexity levels
COMPLEXITIES = ("simple", "medium", "complex")


# ---------------------------------------------------------------------------
# Global Defaults (all overridable via CLI)
# ---------------------------------------------------------------------------
@dataclass
class GeneratorConfig:
    """Master configuration for the synthetic data generator."""
    # Volume & time
    num_events: int = 50_000
    num_days: int = 90
    start_date: str = "2026-09-14"  # YYYY-MM-DD
    seed: int = 42

    # Output
    output_dir: str = "layer3/synthetic/out_full"

    # Realism injectors
    outlier_rate: float = 0.01  # ~1% cold-start latency spikes
    missing_rate: float = 0.005  # ~0.5% missing optional values
    repeat_rate: float = 0.15  # ~15% repeats/paraphrases for semantic cache

    # Department hourly profiles (hour -> relative weight, 0-23 UTC)
    # Business hours heavy, Support longer, Research evening/night
    dept_hourly_weights: dict[str, list[float]] = field(default_factory=lambda: {
        "Engineering": [0.1, 0.05, 0.02, 0.01, 0.01, 0.02, 0.05, 0.3, 0.8, 1.0, 1.0, 0.9, 0.8, 0.7, 0.8, 0.9, 1.0, 0.8, 0.5, 0.3, 0.2, 0.15, 0.1, 0.05],
        "Support": [0.3, 0.2, 0.15, 0.1, 0.1, 0.15, 0.3, 0.6, 0.9, 1.0, 1.0, 0.9, 0.9, 0.8, 0.9, 1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.35, 0.3],
        "Marketing": [0.05, 0.02, 0.01, 0.01, 0.01, 0.02, 0.05, 0.4, 0.8, 1.0, 0.9, 0.8, 0.7, 0.6, 0.7, 0.8, 0.7, 0.5, 0.3, 0.15, 0.1, 0.05, 0.03, 0.02],
        "Legal": [0.02, 0.01, 0.01, 0.01, 0.01, 0.01, 0.02, 0.3, 0.7, 0.9, 0.9, 0.8, 0.7, 0.6, 0.7, 0.8, 0.7, 0.4, 0.15, 0.05, 0.03, 0.02, 0.01, 0.01],
        "Research": [0.4, 0.5, 0.4, 0.3, 0.2, 0.2, 0.3, 0.4, 0.5, 0.6, 0.5, 0.4, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.0, 0.9, 0.7, 0.5, 0.4],
    })

    # Weekday (0-4) vs weekend (5-6) weight multiplier
    weekday_weight: float = 1.0
    weekend_weight: float = 0.3

    # Slow upward trend (events per day increase)
    trend_factor: float = 0.001  # ~0.1% growth per day

    # Spike probability per day
    spike_prob_per_day: float = 0.05

    # Batch size distribution (mostly 1, sometimes 2-8)
    batch_size_probs: list[float] = field(default_factory=lambda: [0.7, 0.15, 0.08, 0.04, 0.02, 0.01])  # for batch 1-6

    # num_gpus_used distribution (mostly 1, rarely 2-4 for largest model)
    num_gpus_probs: list[float] = field(default_factory=lambda: [0.85, 0.1, 0.03, 0.02])  # for 1,2,3,4 GPUs

    # Utilization range per model size
    util_range: dict[str, tuple[float, float]] = field(default_factory=lambda: {
        "small": (0.55, 0.75),    # <= 8B params
        "medium": (0.65, 0.85),   # 8-30B params
        "large": (0.75, 0.95),    # > 30B params
    })

    # TTFT (time to first token) base seconds per complexity
    ttft_base: dict[str, float] = field(default_factory=lambda: {
        "simple": 0.1,
        "medium": 0.3,
        "complex": 0.6,
    })

    # Lognormal noise params for runtime (multiplicative)
    runtime_noise_sigma: float = 0.15

    # Outlier multiplier for cold starts
    outlier_multiplier: float = 5.0

    # Carbon series params
    carbon_daily_amplitude: float = 0.3  # cosine amplitude (30% swing)
    carbon_weekend_factor: float = 0.85  # weekend dip
    carbon_ar1_phi: float = 0.7  # AR(1) persistence
    carbon_ar1_sigma: float = 0.15  # lognormal noise sigma
    carbon_spike_prob_per_hour: float = 0.001  # ~0.1% per hour
    carbon_spike_duration_hours: tuple[int, int] = (6, 24)
    carbon_spike_multiplier: tuple[float, float] = (2.0, 5.0)
    carbon_min_clip: float = 5.0  # minimum gCO2/kWh


def get_config(**overrides) -> GeneratorConfig:
    """Create a GeneratorConfig with optional overrides."""
    return GeneratorConfig(**overrides)


def get_rng(seed: int) -> np.random.Generator:
    """Get a reproducible numpy random generator."""
    return np.random.default_rng(seed)