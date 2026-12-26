# Technology Stack

## Programming Languages
- **Python 3.14+** (configured in `pyproject.toml`: `requires-python = ">=3.14"`).
- All source code, configuration, and tests are Python 3.
- No other languages detected in the repository.

## Frameworks and Libraries (Verified via Imports and Configuration)

### Core Web Framework
- **FastAPI 0.141.1** — Confirmed via `requirements.txt` line 9 and actual imports in `src/ingestion_layer/main.py` (line 2), `src/analytical_engine/main.py` (line 23), and `src/policy_filter/policy.py` (line 18).
- **Starlette 1.6.0** — FastAPI dependency; referenced in `requirements.txt` line 40.

### Database and ORM
- **SQLAlchemy 2.0.54** — Confirmed via `requirements.txt` line 39 and actual imports in `src/ingestion_layer/main.py` (line 3), `src/analytical_engine/main.py` (line 24), and `src/policy_filter/policy.py` (line 20, 21).
- **SQLAlchemy ORM models**: `InferenceEvent`, `HardwareSnapshot` (`src/ingestion_layer/models/model.py`), analytical engine database models.
- **SQLite (`ecogen.db`)** — Project database; connection and session management via SQLAlchemy `session` objects.

### Data Handling
- **Pydantic 2.13.5** — Confirmed via `requirements.txt` line 34 and actual usage in `src/policy_filter/policy.py` (lines 19, 59-105) and `src/ingestion_layer/main.py` (lines 4, 8-9).
- **NumPy 2.5.5** — Confirmed via `requirements.txt` line 14 and actual usage throughout ML modules (e.g., `src/optimization_layer/classifier/model.py` line 17, `src/optimization_layer/predictor/model.py` line 20).
- **Pandas 3.1.2** — Confirmed via `requirements.txt` line 15 and actual usage in ML data pipeline (e.g., `src/optimization_layer/predictor/model.py` line 57, `build_feature_frame` function).

### ML and Optimization
- **LightGBM 4.7.0** — Confirmed via `requirements.txt` line 13 and actual imports in `src/optimization_layer/classifier/model.py` (line 19), `src/optimization_layer/predictor/model.py` (line 22), and `src/optimization_layer/forecaster/model.py` (imports present).
- **scikit-learn 1.10.0** — Confirmed via `requirements.txt` line 16 and actual usage as fallbacks in all three ML submodules (e.g., `HistGradientBoostingClassifier` in `classifier/model.py` line 128, `LinearRegression` in `predictor/model.py` line 115).
- **Joblib 1.6.0** — Confirmed via `requirements.txt` line 12 and actual usage for model persistence (e.g., `joblib.dump`/`joblib.load` in all classifier/predictor/forecaster model files).
- **psutil 7.2.2** — Confirmed via `requirements.txt` line 30 and actual import in `src/ingestion_layer/collectors/hardware_data.py`.

### Utilities and Dev Tools
- **python-dotenv 1.2.3** — Confirmed via `requirements.txt` line 37 and actual import in config files.
- **google-generativeai 0.8.6** — Listed in `requirements.txt` line 20; present but evidence of active use in this project is limited to import presence.
- **google-api-core, google-auth, google-auth-httplib2, google-api-python-client** — Listed in `requirements.txt` lines 11-18; likely Google Cloud integration but not core to EcoGen-AI tracking/optimization logic.
- **uv** — Dependency management and lockfile mechanism (`pyproject.toml`, `uv.lock`). Not a pip package but the session's package installer.

## Dependency Analysis

### Direct vs. Transitive
| Library | Direct (requirements.txt/pyproject.toml) | Transitive / Dependency of Dependencies |
| :--- | :--- | :--- |
| `fastapi` | Direct | `starlette`, `typing-extensions`, `pydantic` |
| `sqlalchemy` | Direct | Numerous (cachetools, colorama, etc.) |
| `lightgbm` | Direct | `numpy`, `pandas`, `sklearn` (version-dependent) |
| `scikit-learn` | Direct | `numpy`, `scipy` |
| `joblib` | Direct | `numpy` |
| `psutil` | Direct | — |
| `pydantic` | Direct | `typing-extensions` |

### Consistency Between Config Files
- `requirements.txt`: Contains 46 dependency entries (pinned to specific versions).
- `pyproject.toml`: Lists 13 core dependencies (fastapi, google-generativeai, joblib, lightgbm, numpy, pandas, psutil, pydantic, python-dotenv, requests, scikit-learn, sqlalchemy, uvicorn). Omits several packages present in `requirements.txt` (e.g., certifi, cffi, charset-normalizer, cryptography, idna, etc.), likely because `uv` resolves transitive dependencies automatically.
- `uv.lock`: Used for deterministic installs; not manually inspected but assumed to reconcile differences.

### Actively Used vs. Present but Unused
- **Actively used**: FastAPI, SQLAlchemy, Pydantic, NumPy, Pandas, LightGBM, scikit-learn, Joblib, psutil.
- **Present in requirements but lower evidence**: google-* packages (import presence not verified in core project logic), `certifi`, `cryptography`, `httplib2`, `idna`, `urllib3` (standard pip transitive deps).
- **Configuration-only**: `uv.lock` manages exact versions; no direct import verification needed.

## Python Environment
- **Project Python requirement**: `>=3.14` (from `pyproject.toml`).
- **Virtual environment**: Not explicitly configured in repository; standard `uv` usage assumed.
- **Package manager**: `uv` (evidenced by `uv.lock` presence and `uv add` command references in `src/optimization_layer/README.md`).
- **Interpreter**: Not directly inspectable without running, but `pyproject.toml` declares `pythonPlatform = "Linux"` and `pythonPath = ".venv/bin/python"`.

## Database Technologies
- **Primary Database**: SQLite (`ecogen.db` at project root).
- **ORM**: SQLAlchemy 2.0.54 (object-relational mapping).
- **Session Management**: `get_database` dependency in `src/ingestion_layer/main.py`, `get_database` in `src/analytical_engine/main.py`.
- **Migration**: `src/ingestion_layer/database/migrate.py` present (migration logic not fully inspected).

## ML Technologies
- **Gradient Boosting**: LightGBM primary, scikit-learn HistGradientBoosting as fallback.
- **Linear Models**: LogisticRegression (classifier baseline), LinearRegression (predictor baseline).
- **Feature Extraction**: TfidfVectorizer (text), OneHotEncoder (categorical), custom LengthFeatures.
- **Model Persistence**: joblib (`*.joblib`); metadata in `*.json` files.
- **Training Strategy**: Time-based splits (`common.splits`) — never random splits, per project CLAUDE.md rules.

## Frontend Technologies
- **HTML**: `static/index.html`.
- **CSS**: `static/css/style.css`.
- **JavaScript**: `static/js/app.js`, `static/js/charts.js` — likely Chart.js or similar for chart rendering.
- **API Communication**: Frontend presumably calls `/analytics/*` FastAPI endpoints; static inspection confirms endpoint references but no live connection verified.

## Testing Tools
- **pytest 9.2.0+** — Listed in `pyproject.toml` dev group; `requirements.txt` does not list pytest directly (it is a dev dependency).
- **Test Files**: `tests/test.py`, `tests/verify_all.py`, `Synthetic_Data_Generator/tests/test_synthetic.py`.

## Configuration and Dependency Inconsistencies
- `requirements.txt` has 46 entries; `pyproject.toml` has 13 core entries. The discrepancy is resolved by `uv` handling transitive dependencies automatically. This is not treated as an error; `uv.lock` is the authoritative snapshot.
- Some `google-*` packages are in `requirements.txt` but may be legacy or for future integration; not core to current EcoGen-AI functionality.
- `uv` is the active package manager; `pip` may also function but `uv` is configured in `pyproject.toml`.
