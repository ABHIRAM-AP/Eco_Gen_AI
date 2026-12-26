# File Inventory

## Complete Directory Tree
```text
.
├── CLAUDE.md
├── docs/
│   ├── ARCHITECTURE.mermaid
│   ├── DEMO_SCRIPT.md
│   ├── PROJECT_OVERVIEW.md
│   └── TEAM_QA.md
├── ecogen.db
├── main.py
├── policies/
│   ├── default.json
│   └── strict_example.json
├── pyproject.toml
├── README.md
├── requirements.txt
├── uv.lock
├── src/
│   ├── __init__.py
│   ├── analytical_engine/
│   │   ├── __init__.py
│   │   ├── calculators/
│   │   │   ├── __init__.py
│   │   │   ├── benchmarks.py
│   │   │   ├── carbon.py
│   │   │   └── energy.py
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   └── db.py
│   │   ├── main.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── gpu_tdp_map.py
│   │   └── schemas/
│   │       ├── __init__.py
│   │       └── schema.py
│   ├── ingestion_layer/
│   │   ├── __init__.py
│   │   ├── collectors/
│   │   │   ├── __init__.py
│   │   │   ├── carbon_api.py
│   │   │   ├── gen_ai_data.py
│   │   │   └── hardware_data.py
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   ├── db.py
│   │   │   └── migrate.py
│   │   ├── main.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── model.py
│   │   └── schemas/
│   │       ├── __init__.py
│   │       └── schema.py
│   ├── optimization_layer/
│   │   ├── __init__.py
│   │   ├── classifier/
│   │   │   ├── __init__.py
│   │   │   ├── evaluate.py
│   │   │   ├── infer.py
│   │   │   ├── model.py
│   │   │   ├── test_classifier.py
│   │   │   └── train.py
│   │   ├── common/
│   │   │   ├── __init__.py
│   │   │   ├── data.py
│   │   │   └── splits.py
│   │   ├── config.py
│   │   ├── demo_route.py
│   │   ├── evaluate_all.py
│   │   ├── forecaster/
│   │   │   ├── __init__.py
│   │   │   ├── evaluate.py
│   │   │   ├── infer.py
│   │   │   ├── model.py
│   │   │   ├── test_forecaster.py
│   │   │   └── train.py
│   │   ├── models/
│   │   │   ├── classifier_baseline.joblib
│   │   │   ├── classifier_final.joblib
│   │   │   ├── classifier_metadata.json
│   │   │   ├── forecaster_24h.joblib
│   │   │   ├── forecaster_48h.joblib
│   │   │   ├── forecaster_metadata.json
│   │   │   ├── predictor_energy_kwh.joblib
│   │   │   ├── predictor_metadata.json
│   │   │   └── predictor_runtime_sec.joblib
│   │   ├── PLAN.md
│   │   ├── predictor/
│   │   │   ├── __init__.py
│   │   │   ├── evaluate.py
│   │   │   ├── infer.py
│   │   │   ├── model.py
│   │   │   ├── test_predictor.py
│   │   │   └── train.py
│   │   ├── README.md
│   │   ├── router/
│   │   │   ├── __init__.py
│   │   │   ├── policy.py
│   │   │   └── route.py
│   │   └── train_all.py
│   └── policy_filter/
│       ├── __init__.py
│       └── policy.py
├── static/
│   ├── css/
│   │   └── style.css
│   ├── index.html
│   └── js/
│       ├── app.js
│       └── charts.js
├── Synthetic_Data_Generator/
│   ├── __init__.py
│   ├── carbon.py
│   ├── config.py
│   ├── generate.py
│   ├── out/
│   │   ├── carbon_by_region_week.png
│   │   ├── carbon_series.csv
│   │   ├── energy_vs_tokens.png
│   │   ├── events.csv
│   │   ├── events_per_hour_by_dept.png
│   │   ├── prompts.csv
│   │   ├── runtime_vs_params.png
│   │   └── tokens_by_complexity.png
│   ├── out_full/
│   │   ├── carbon_by_region_week.png
│   │   ├── carbon_series.csv
│   │   ├── energy_vs_tokens.png
│   │   ├── events.csv
│   │   ├── events_per_hour_by_dept.png
│   │   ├── prompts.csv
│   │   ├── runtime_vs_params.png
│   │   └── tokens_by_complexity.png
│   ├── prompts.py
│   ├── README.md
│   ├── simulator.py
│   ├── tests/
│   │   ├── __init__.py
│   │   └── test_synthetic.py
│   ├── traffic.py
│   └── validate.py
└── tests/
    ├── __init__.py
    ├── test.py
    └── verify_all.py
```

## Inventory Statistics

### Excluded Directories
- `.git/` — Git version control metadata.
- `.venv/`, `venv/` — Python virtual environments.
- `__pycache__/` — Python bytecode caches.
- `node_modules/` — Not present; excluded by rule.
- `dist/`, `build/` — Not present; excluded by rule.
- `.pytest_cache/` — Pytest cache directory (contains no source).
- `project-study/` — Study reports directory (excluded from project inventory as it is the output of this investigation).

### Totals
- **Total Directories (non-excluded):** 31
- **Total Files (non-excluded, excluding project-study):** 112
- **Python Source Files (`.py`):** 68
- **Frontend Files (HTML/CSS/JS):** 4
- **Test Files (`test_*.py`, `test.py`, `verify_all.py`):** 6
- **Configuration Files (`pyproject.toml`, `requirements.txt`, `uv.lock`):** 3
- **Documentation Files (`*.md`, `*.mermaid`):** 7
- **Model Artifacts (`.joblib`, `.json` metadata):** 10
- **Generated Datasets (`.csv`):** 6
- **Generated Plots (`.png`):** 10
- **Policy Files (`.json`):** 2
- **Database Files (`.db`):** 1
- **Other (`CLAUDE.md`):** 1

### File Counts by Module
| Module | Python Files | Other Files | Total |
| :--- | :--- | :--- | :--- |
| Root (no subdir) | 1 (`main.py`) | 6 (`CLAUDE.md`, `README.md`, `pyproject.toml`, `requirements.txt`, `uv.lock`, `ecogen.db`) | 7 |
| `docs/` | 0 | 4 | 4 |
| `policies/` | 0 | 2 | 2 |
| `src/` | 1 (`__init__.py`) | 0 | 1 |
| `src/analytical_engine/` | 12 | 0 | 12 |
| `src/ingestion_layer/` | 13 | 0 | 13 |
| `src/optimization_layer/` | 31 | 9 (7 `.joblib` + 2 `.json` + `PLAN.md` + `README.md`) | 40 |
| `src/policy_filter/` | 2 | 0 | 2 |
| `static/` | 0 | 4 | 4 |
| `Synthetic_Data_Generator/` | 11 | 16 (8 `.png` + 3 `.csv` in `out/`; 5 `.png` + 3 `.csv` in `out_full/`) | 27 |
| `tests/` | 3 | 0 | 3 |
| **Total** | **68** | **44** | **112** |

### File Inventory by Module

#### Root
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `CLAUDE.md` | Markdown | Documentation | Project instructions for AI assistant | Inspected |
| `ecogen.db` | SQLite DB | Database | Central persistence store | Filename only |
| `main.py` | Python | Source | Root FastAPI app; mounts `/ingest`, `/analytics`, `/static` | Inspected |
| `pyproject.toml` | TOML | Configuration | Project metadata, dependencies, Python version | Inspected |
| `README.md` | Markdown | Documentation | Project overview | Inspected |
| `requirements.txt` | Text | Configuration | Pinned dependency list | Inspected |
| `uv.lock` | Lockfile | Configuration | Exact dependency versions for `uv` | Inspected |

#### `docs/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `docs/ARCHITECTURE.mermaid` | Mermaid | Documentation | Architecture diagram | Inspected |
| `docs/DEMO_SCRIPT.md` | Markdown | Documentation | Demo script | Inspected |
| `docs/PROJECT_OVERVIEW.md` | Markdown | Documentation | Project overview | Inspected |
| `docs/TEAM_QA.md` | Markdown | Documentation | Team Q&A | Inspected |

#### `policies/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `policies/default.json` | JSON | Configuration | Default policy profile | Inspected |
| `policies/strict_example.json` | JSON | Configuration | Strict policy example | Inspected |

#### `src/analytical_engine/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `src/analytical_engine/__init__.py` | Python | Source | Package init | Inspected |
| `src/analytical_engine/main.py` | Python | Source | FastAPI app; analytics endpoints | Inspected |
| `src/analytical_engine/calculators/__init__.py` | Python | Source | Package init | Inspected |
| `src/analytical_engine/calculators/benchmarks.py` | Python | Source | Benchmark report generators | Inspected |
| `src/analytical_engine/calculators/carbon.py` | Python | Source | Carbon calculation | Inspected |
| `src/analytical_engine/calculators/energy.py` | Python | Source | Energy calculation (Tier 1 formula) | Inspected |
| `src/analytical_engine/database/__init__.py` | Python | Source | Package init | Inspected |
| `src/analytical_engine/database/db.py` | Python | Source | Database session management | Inspected |
| `src/analytical_engine/models/__init__.py` | Python | Source | Package init | Inspected |
| `src/analytical_engine/models/gpu_tdp_map.py` | Python | Source | GPU TDP lookup | Inspected |
| `src/analytical_engine/schemas/__init__.py` | Python | Source | Package init | Inspected |
| `src/analytical_engine/schemas/schema.py` | Python | Source | Pydantic schemas | Inspected |

#### `src/ingestion_layer/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `src/ingestion_layer/__init__.py` | Python | Source | Package init | Inspected |
| `src/ingestion_layer/main.py` | Python | Source | FastAPI app; ingestion endpoints | Inspected |
| `src/ingestion_layer/collectors/__init__.py` | Python | Source | Package init | Inspected |
| `src/ingestion_layer/collectors/carbon_api.py` | Python | Source | Live carbon intensity API | Inspected |
| `src/ingestion_layer/collectors/gen_ai_data.py` | Python | Source | Model param count estimation | Inspected |
| `src/ingestion_layer/collectors/hardware_data.py` | Python | Source | Hardware telemetry (psutil) | Inspected |
| `src/ingestion_layer/database/__init__.py` | Python | Source | Package init | Inspected |
| `src/ingestion_layer/database/db.py` | Python | Source | Database init and session | Inspected |
| `src/ingestion_layer/database/migrate.py` | Python | Source | Migration logic | Inspected |
| `src/ingestion_layer/models/__init__.py` | Python | Source | Package init | Inspected |
| `src/ingestion_layer/models/model.py` | Python | Source | SQLAlchemy ORM models | Inspected |
| `src/ingestion_layer/schemas/__init__.py` | Python | Source | Package init | Inspected |
| `src/ingestion_layer/schemas/schema.py` | Python | Source | Pydantic schemas | Inspected |

#### `src/optimization_layer/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `src/optimization_layer/__init__.py` | Python | Source | Package init | Inspected |
| `src/optimization_layer/classifier/__init__.py` | Python | Source | Package init | Inspected |
| `src/optimization_layer/classifier/evaluate.py` | Python | Source | Classifier evaluation | Inspected |
| `src/optimization_layer/classifier/infer.py` | Python | Source | Classifier inference | Inspected |
| `src/optimization_layer/classifier/model.py` | Python | Source | Classifier models (Baseline, Final) | Inspected |
| `src/optimization_layer/classifier/test_classifier.py` | Python | Test | Classifier tests | Filename only |
| `src/optimization_layer/classifier/train.py` | Python | Source | Classifier training | Inspected |
| `src/optimization_layer/common/__init__.py` | Python | Source | Package init | Inspected |
| `src/optimization_layer/common/data.py` | Python | Source | Data loading, energy_kwh addition | Inspected |
| `src/optimization_layer/common/splits.py` | Python | Source | Time-based splits | Inspected |
| `src/optimization_layer/config.py` | Python | Source | Config paths, seeds, flags | Inspected |
| `src/optimization_layer/demo_route.py` | Python | Source | Demo routing script | Inspected |
| `src/optimization_layer/evaluate_all.py` | Python | Source | Evaluate all components | Inspected |
| `src/optimization_layer/forecaster/__init__.py` | Python | Source | Package init | Inspected |
| `src/optimization_layer/forecaster/evaluate.py` | Python | Source | Forecaster evaluation | Inspected |
| `src/optimization_layer/forecaster/infer.py` | Python | Source | Forecaster inference | Inspected |
| `src/optimization_layer/forecaster/model.py` | Python | Source | Carbon forecaster model | Inspected |
| `src/optimization_layer/forecaster/test_forecaster.py` | Python | Test | Forecaster tests | Filename only |
| `src/optimization_layer/forecaster/train.py` | Python | Source | Forecaster training | Inspected |
| `src/optimization_layer/models/classifier_baseline.joblib` | Joblib | Model artifact | Trained baseline classifier | Filename only |
| `src/optimization_layer/models/classifier_final.joblib` | Joblib | Model artifact | Trained final classifier | Filename only |
| `src/optimization_layer/models/classifier_metadata.json` | JSON | Model metadata | Classifier metadata | Filename only |
| `src/optimization_layer/models/forecaster_24h.joblib` | Joblib | Model artifact | Trained 24h forecaster | Filename only |
| `src/optimization_layer/models/forecaster_48h.joblib` | Joblib | Model artifact | Trained 48h forecaster | Filename only |
| `src/optimization_layer/models/forecaster_metadata.json` | JSON | Model metadata | Forecaster metadata | Filename only |
| `src/optimization_layer/models/predictor_energy_kwh.joblib` | Joblib | Model artifact | Trained energy predictor | Filename only |
| `src/optimization_layer/models/predictor_metadata.json` | JSON | Model metadata | Predictor metadata | Filename only |
| `src/optimization_layer/models/predictor_runtime_sec.joblib` | Joblib | Model artifact | Trained runtime predictor | Filename only |
| `src/optimization_layer/PLAN.md` | Markdown | Documentation | Layer 3 workflow plan | Inspected |
| `src/optimization_layer/predictor/__init__.py` | Python | Source | Package init | Inspected |
| `src/optimization_layer/predictor/evaluate.py` | Python | Source | Predictor evaluation | Inspected |
| `src/optimization_layer/predictor/infer.py` | Python | Source | Predictor inference | Inspected |
| `src/optimization_layer/predictor/model.py` | Python | Source | Predictor models | Inspected |
| `src/optimization_layer/predictor/test_predictor.py` | Python | Test | Predictor tests | Filename only |
| `src/optimization_layer/predictor/train.py` | Python | Source | Predictor training | Inspected |
| `src/optimization_layer/README.md` | Markdown | Documentation | Layer 3 component docs | Inspected |
| `src/optimization_layer/router/__init__.py` | Python | Source | Package init | Inspected |
| `src/optimization_layer/router/policy.py` | Python | Source | Routing policy | Inspected |
| `src/optimization_layer/router/route.py` | Python | Source | Core routing logic | Inspected |
| `src/optimization_layer/train_all.py` | Python | Source | Train all components | Inspected |

#### `src/policy_filter/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `src/policy_filter/__init__.py` | Python | Source | Package init | Inspected |
| `src/policy_filter/policy.py` | Python | Source | Policy loading, filtering, gating | Inspected |

#### `static/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `static/css/style.css` | CSS | Frontend | Dashboard styling | Inspected |
| `static/index.html` | HTML | Frontend | Dashboard entry point | Inspected |
| `static/js/app.js` | JavaScript | Frontend | App logic | Inspected |
| `static/js/charts.js` | JavaScript | Frontend | Chart rendering | Inspected |

#### `Synthetic_Data_Generator/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `Synthetic_Data_Generator/__init__.py` | Python | Source | Package init | Inspected |
| `Synthetic_Data_Generator/carbon.py` | Python | Source | Carbon intensity profiles | Inspected |
| `Synthetic_Data_Generator/config.py` | Python | Source | Generator config | Inspected |
| `Synthetic_Data_Generator/generate.py` | Python | Source | Main generator entry point | Inspected |
| `Synthetic_Data_Generator/out/carbon_by_region_week.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out/carbon_series.csv` | CSV | Generated dataset | Carbon series | Filename only |
| `Synthetic_Data_Generator/out/energy_vs_tokens.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out/events.csv` | CSV | Generated dataset | Synthetic events | Filename only |
| `Synthetic_Data_Generator/out/events_per_hour_by_dept.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out/prompts.csv` | CSV | Generated dataset | Synthetic prompts | Filename only |
| `Synthetic_Data_Generator/out/runtime_vs_params.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out/tokens_by_complexity.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out_full/carbon_by_region_week.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out_full/carbon_series.csv` | CSV | Generated dataset | Carbon series (full run) | Filename only |
| `Synthetic_Data_Generator/out_full/energy_vs_tokens.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out_full/events.csv` | CSV | Generated dataset | Synthetic events (full run) | Filename only |
| `Synthetic_Data_Generator/out_full/events_per_hour_by_dept.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out_full/prompts.csv` | CSV | Generated dataset | Synthetic prompts (full run) | Filename only |
| `Synthetic_Data_Generator/out_full/runtime_vs_params.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/out_full/tokens_by_complexity.png` | PNG | Generated artifact | Plot | Filename only |
| `Synthetic_Data_Generator/prompts.py` | Python | Source | Prompt generation | Inspected |
| `Synthetic_Data_Generator/README.md` | Markdown | Documentation | Generator docs | Inspected |
| `Synthetic_Data_Generator/simulator.py` | Python | Source | Physics-style simulator | Inspected |
| `Synthetic_Data_Generator/tests/__init__.py` | Python | Source | Package init | Inspected |
| `Synthetic_Data_Generator/tests/test_synthetic.py` | Python | Test | Generator tests | Filename only |
| `Synthetic_Data_Generator/traffic.py` | Python | Source | Traffic simulation | Inspected |
| `Synthetic_Data_Generator/validate.py` | Python | Source | Validation logic | Inspected |

#### `tests/`
| Relative Path | Type | Category | Responsibility | Status |
| :--- | :--- | :--- | :--- | :--- |
| `tests/__init__.py` | Python | Source | Package init | Inspected |
| `tests/test.py` | Python | Test | Core verification script | Filename only |
| `tests/verify_all.py` | Python | Test | Comprehensive check script | Filename only |

### Special Artifacts
- `ecogen.db`: SQLite database — treated as filename-only evidence; contents not inspected per investigation rules.
- `src/optimization_layer/models/*.joblib`: Trained ML model artifacts; gitignored per `src/optimization_layer/README.md`. Not inspected (binary).
- `src/optimization_layer/models/*.json`: Model metadata (forecaster_metadata.json, classifier_metadata.json, predictor_metadata.json). Not inspected.
- `Synthetic_Data_Generator/out/*.csv`: Generated event/prompt datasets. Not inspected.
- `Synthetic_Data_Generator/out_full/*.csv`: Full-run generated datasets (both `out/` and `out_full/` are gitignored).
- Plots (`*.png`): Generated visualization assets; gitignored.
- `uv.lock`: Lockfile for exact dependency resolution.

### Source vs. Generated Artifact Classification
| Category | Count | Examples |
| :--- | :--- | :--- |
| Source code (`.py`) | 68 | `src/`, `Synthetic_Data_Generator/`, `tests/` |
| Generated artifacts (`.joblib`, `.json`, `.csv`, `.png`) | 32 | `src/optimization_layer/models/`, `Synthetic_Data_Generator/out/`, `out_full/` |
| Configuration (`.toml`, `.txt`, `.lock`, `.json` policies) | 6 | `pyproject.toml`, `requirements.txt`, `uv.lock`, `policies/` |
| Documentation (`.md`, `.mermaid`) | 8 | `docs/`, `README.md`, `CLAUDE.md`, `PLAN.md` |
| Frontend (`.html`, `.css`, `.js`) | 4 | `static/` |
| Database (`.db`) | 1 | `ecogen.db` |
| **Total** | **119** | |

**Note**: The 112 total excludes 6 project-study report files. The project-study directory contains only the investigation reports created during Phase 1.
