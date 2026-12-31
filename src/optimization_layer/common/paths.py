from __future__ import annotations
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
OPTIMIZATION_DIR = REPO_ROOT / "src"/"optimization_layer"
MODELS_DIR = OPTIMIZATION_DIR / "models"
DATA_DIR = REPO_ROOT / "Synthetic_Data_Generator " / "out_full"

DEFAULT_CARBON_CSV = DATA_DIR / "carbon_series.csv"
DEFAULT_EVENTS_CSV = DATA_DIR / "events.csv"
