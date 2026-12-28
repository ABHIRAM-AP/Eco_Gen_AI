"""
Layer 3 Optimization Layer configuration.

Central, repo-root-relative paths, fixed seeds, constants, and optional-dependency
availability flags. All paths are derived relative to this file so nothing depends
on absolute paths (runs locally and in Google Colab).
"""

from __future__ import annotations

from pathlib import Path

# Project root: src/optimization_layer/ -> src/ -> <root>
PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent.parent
LAYER_DIR: Path = Path(__file__).resolve().parent

# Fixed seeds for full reproducibility
SEED: int = 42

# Synthetic training data (gitignored, exists locally only).
# NOTE: the generator directory is named with a trailing space on disk.
SYNTHETIC_DIR: Path = PROJECT_ROOT / "Synthetic_Data_Generator "
OUT_FULL_DIR: Path = SYNTHETIC_DIR / "out_full"
OUT_DIR: Path = SYNTHETIC_DIR / "out"

EVENTS_CSV: Path = OUT_FULL_DIR / "events.csv"
PROMPTS_CSV: Path = OUT_FULL_DIR / "prompts.csv"
CARBON_SERIES_CSV: Path = OUT_FULL_DIR / "carbon_series.csv"

# Layer 3 artifacts
MODELS_DIR: Path = LAYER_DIR / "models"
REPORTS_DIR: Path = LAYER_DIR / "reports"

REGIONS: tuple[str, ...] = ("UK", "India", "Germany", "US-West", "Norway")
COMPLEXITIES: tuple[str, ...] = ("simple", "medium", "complex")
TASK_TYPES: tuple[str, ...] = ("chat", "summarization", "code", "extraction", "reasoning", "translation")

# Layer 2 energy formula constant (reused, not re-derived): watt-seconds per kWh
WS_PER_KWH: float = 3_600_000.0


def try_import(import_name: str, feature: str) -> bool:
    """Return True if an optional dependency is importable, else False.

    Used so LightGBM / FAISS / sentence-transformers degrade gracefully to
    sklearn / numpy / TF-IDF fallbacks.
    """
    try:
        __import__(import_name)
        return True
    except ImportError:
        return False


HAS_LIGHTGBM: bool = try_import("lightgbm", "gradient boosting")
HAS_FAISS: bool = try_import("faiss", "vector index")
HAS_SENTENCE_TRANSFORMERS: bool = try_import("sentence_transformers", "semantic embeddings")

__all__ = [
    "PROJECT_ROOT",
    "LAYER_DIR",
    "SEED",
    "SYNTHETIC_DIR",
    "OUT_FULL_DIR",
    "OUT_DIR",
    "EVENTS_CSV",
    "PROMPTS_CSV",
    "CARBON_SERIES_CSV",
    "MODELS_DIR",
    "REPORTS_DIR",
    "REGIONS",
    "COMPLEXITIES",
    "TASK_TYPES",
    "WS_PER_KWH",
    "try_import",
    "HAS_LIGHTGBM",
    "HAS_FAISS",
    "HAS_SENTENCE_TRANSFORMERS",
]
