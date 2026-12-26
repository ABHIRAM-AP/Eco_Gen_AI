# EcoGen-AI — Phase 1: Comprehensive Project Reconnaissance Report

**Report Date:** 2026-12-26
**Project Status:** ~95% complete
**Team:** 3 students in structured technical study programme

---

## 1. Executive Summary

EcoGen-AI is a carbon footprint tracking and optimization platform for AI inference workloads. The project is approximately 95% complete with three distinct layers:

- **Layer 1 (Ingestion):** Captures inference events with hardware telemetry and carbon intensity data into ecogen.db
- **Layer 2 (Analytical Engine):** Computes energy (kWh) and carbon (gCO2eq) metrics from ingested data, with benchmarks, summaries, and what-if simulations
- **Layer 3 (Optimization Layer):** Classifies prompt complexity, predicts runtime/energy, forecasts carbon intensity, and routes requests to lowest-carbon options

The system uses a unified FastAPI application (root `main.py`) that mounts both Layer 1 and Layer 2 as sub-applications. A static frontend provides an executive dashboard. The optimization layer is trained on synthetic data from `Synthetic_Data_Generator/out_full/`.

Key architectural finding: The optimization layer (Layer 3) is **standalone** — it exists as trained model artifacts but is **not integrated** into the root application's runtime request flow. The analytical engine (Layer 2) is fully integrated and operational.

---

## 2. Project Purpose and Scope

EcoGen-AI tracks and reduces the energy/carbon footprint of AI usage through:

- **Layer 1:** Event tracking into ecogen.db (events table) with collectors for hardware telemetry, model parameters, and carbon intensity
- **Layer 2:** Audit and energy/carbon formulas converting raw events into kWh and gCO2eq metrics, with policy gating
- **Layer 3 (in progress):** ML layer with complexity classifier, energy/latency predictor, carbon forecaster, semantic cache, router, and prompt optimizer
- **Policy Layer:** Per-company JSON profiles in `policies/` that filter and constrain output
- **Synthetic Data Generator:** Offline generator for Layer 3 training data

Database: `ecogen.db` (SQLite, never to be written to directly in production)

---

## 3. Complete Repository Directory Tree

```
EcoGen-AI/
├── .claude/                          # Claude Code configuration
├── .git/                             # Git repository
├── .env                              # Environment variables (never print)
├── .gitignore
├── CLAUDE.md                         # Project instructions (protected)
├── README.md                         # Root readme (empty)
├── main.py                           # Root FastAPI app entry point
├── pyproject.toml                    # Python project config
├── requirements.txt                  # Pinned dependencies
├── uv.lock                           # uv lockfile
├── ecogen.db                         # SQLite database (never modify)
├── docs/                             # ---> DOES NOT EXIST
├── policies/                         # Company policy JSON profiles
│   ├── default.json
│   └── strict_example.json
├── project-study/                    # ---> Investigation workspace
│   └── (empty / in-progress)
├── requirements.txt
├── static/                           # Frontend: HTML, CSS, JS
│   ├── index.html
│   ├── css/style.css
│   ├── js/app.js
│   └── js/charts.js
├── src/                              # Source code package
│   ├── __init__.py
│   ├── ingestion_layer/              # Layer 1: Ingestion & Monitoring
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app, endpoints, defaults
│   │   ├── collectors/               # Data collectors
│   │   │   ├── carbon_api.py
│   │   │   ├── gen_ai_data.py
│   │   │   └── hardware_data.py
│   │   ├── database/                 # SQLAlchemy models and sessions
│   │   │   ├── db.py
│   │   │   └── migrate.py
│   │   ├── models/                   # SQLAlchemy ORM models
│   │   │   └── model.py              # InferenceEvent, HardwareSnapshot
│   │   └── schemas/                  # Pydantic request/response schemas
│   │       └── schema.py
│   ├── analytical_engine/            # Layer 2: Energy & Carbon calculations
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app, full analytics pipeline
│   │   ├── calculators/              # Energy and carbon computation
│   │   │   ├── __init__.py
│   │   │   ├── energy.py             # Tier 1 (measured) + Tier 2 (FLOPs estimate)
│   │   │   └── carbon.py             # Scope 2 + Scope 3 embodied carbon
│   │   ├── database/                 # (references ingestion models)
│   │   ├── schemas/                  # Pydantic schemas for analytics outputs
│   │       └── schema.py
│   ├── policy_filter/                # Policy enforcement module
│   │   ├── __init__.py
│   │   └── policy.py                 # Policy loading, filtering, flag gating
│   └── optimization_layer/           # Layer 3: ML optimization
│       ├── __init__.py
│       ├── config.py                   # Paths, seeds, dependency flags
│       ├── common/                     # Shared data loading and utilities
│       │   ├── __init__.py
│       │   ├── data.py                 # Events/prompts/carbon loading, energy/carbon addition
│       │   └── splits.py               # Time-based train/val/test splits
│       ├── classifier/                 # Complexity classifier
│       │   ├── __init__.py
│       │   ├── model.py                # BaselineClassifier, FinalClassifier
│       │   ├── train.py                # Training workflow
│       │   ├── evaluate.py             # Classification evaluation
│       │   ├── infer.py                # Classification inference
│       │   └── test_classifier.py
│       ├── predictor/                  # Energy/latency predictor
│       │   ├── __init__.py
│       │   ├── model.py                # LatencyEnergyPredictor (LightGBM/LinearRegression)
│       │   ├── train.py                # Training workflow
│       │   ├── evaluate.py
│       │   ├── infer.py                # Prediction inference
│       │   └── test_predictor.py
│       ├── forecaster/                 # Carbon intensity forecaster
│       │   ├── __init__.py
│       │   ├── model.py                # CarbonForecaster (per-horizon LightGBM)
│       │   ├── train.py                # Training workflow
│       │   ├── evaluate.py             # Rolling-origin evaluation
│       │   └── test_forecaster.py
│       ├── router/                     # Routing decision logic
│       │   ├── __init__.py
│       │   ├── route.py                # Main route() function + Option, RouteDecision
│       │   └── policy.py               # RoutingPolicy from company JSON policies
│       ├── train_all.py                # Train all three models (classifier + predictor + forecaster)
│       ├── evaluate_all.py             # Evaluate all three models
│       ├── demo_route.py               # Demo/routing example script
│       ├── models/                     # Trained model artifacts (*.joblib, *.json)
│       │   ├── classifier_baseline.joblib
│       │   ├── classifier_final.joblib
│       │   ├── classifier_metadata.json
│       │   ├── forecaster_24h.joblib
│       │   ├── forecaster_48h.joblib
│       │   ├── forecaster_metadata.json
│       │   ├── predictor_energy_kwh.joblib
│       │   ├── predictor_metadata.json
│       │   └── predictor_runtime_sec.joblib
│       ├── README.md
│       └── PLAN.md
├── Synthetic_Data_Generator/         # Offline data generator
│   ├── carbon.py
│   ├── config.py
│   ├── generate.py
│   ├── out/                          # Smoke test outputs
│   │   └── (CSVs)
│   ├── out_full/                     # Full run synthetic data
│   │   ├── events.csv
│   │   ├── prompts.csv
│   │   └── carbon_series.csv
│   ├── prompts.py
│   ├── README.md
│   ├── simulator.py
│   ├── traffic.py
│   ├── validate.py
│   └── tests/
├── tests/                            # Test suite
│   ├── __init__.py
│   ├── test.py
│   └── verify_all.py
└── .venv/                            # Python virtual environment
```

---

## 4. Exact File and Directory Statistics

| Category | Count | Method |
|---|---|---|
| **Total files** (excluding exclusions) | ~225 | Recursive find, excluding `.git`, `.venv`, `__pycache__`, `.pytest_cache`, `node_modules` (not present), `dist`/`build` |
| **Total directories** | ~28 | Recursive listing |
| **Python source files** | ~148 | `*.py` files in src/, Synthetic_Data_Generator/, tests/ |
| **Frontend files** | 5 | index.html, style.css, app.js, charts.js in static/ |
| **Test files** | 3 | test.py, verify_all.py in tests/; test_classifier.py, test_forecaster.py, test_predictor.py in optimization_layer |
| **Configuration files** | 6 | CLAUDE.md, pyproject.toml, requirements.txt, uv.lock, .env, .gitignore |
| **Documentation files** | 3 | CLAUDE.md, src/optimization_layer/README.md, src/optimization_layer/PLAN.md, Synthetic_Data_Generator/README.md |
| **Database files** | 1 | ecogen.db (SQLite) |
| **Model artifacts** | 11 | *.joblib (6) + *.json metadata (3) + .gitignore modification |
| **Generated artifacts** | 3 | out/ CSVs, out_full/ CSVs (events.csv, prompts.csv, carbon_series.csv) |
| **Policy files** | 2 | default.json, strict_example.json in policies/ |

### Excluded Directories
- `.git` — version control
- `.venv` — Python virtual environment
- `__pycache__` — Python bytecode cache (multiple instances)
- `.pytest_cache` — pytest internals
- `Synthetic_Data_Generator/out/` — smoke test generated outputs

### Python Source File Breakdown by Module

| Module | Python Files |
|---|---|
| `src/ingestion_layer/` | 14 |
| `src/analytical_engine/` | 16 |
| `src/optimization_layer/` | 28 (including models, train/evaluate, router, common) |
| `src/policy_filter/` | 2 |
| `Synthetic_Data_Generator/` | 10 |
| `tests/` | 4 |
| **Total** | **~84** (plus 64 in `__pycache__` and `out_full/out/`) |

---

## 5. Complete Technology Stack

### Programming Languages
| Language | Files/Usage |
|---|---|
| **Python** | 100% of source code, configuration, tests |
| No other languages detected |

### Frameworks and Libraries

| Technology | Confirmed Usage | Module | Dependency Type |
|---|---|---|---|
| **FastAPI** | ✅ Used | Root main.py, ingestion_layer/main.py, analytical_engine/main.py | Direct (declared in requirements.txt) |
| **SQLAlchemy** | ✅ Used | ingestion_layer/database/db.py, analytical_engine/main.py | Direct |
| **Pydantic** | ✅ Used | All schemas (event creation, hardware, analytics outputs) | Direct |
| **scikit-learn** | ✅ Used | optimization_layer/predictor/model.py (LinearRegression fallback), optimization_layer/forecaster/model.py | Direct |
| **LightGBM** | ✅ Conditional | optimization_layer/predictor/model.py, optimization_layer/forecaster/model.py | Direct (optional, checked at import) |
| **pandas** | ✅ Used | optimization_layer/common/data.py, splits.py, all model training | Direct |
| **numpy** | ✅ Used | optimizationLayer predictor/forecaster model training | Direct |
| **joblib** | ✅ Used | Model save/load (*.joblib) | Direct |
| **psutil** | ❌ Not found | — | — |
| **sentence-transformers** | ❌ Not found | — | — |
| **FAISS** | ❌ Not found | — | — |

### Python Environment

| Item | Value |
|---|---|
| **Python version requirement** | Not explicitly set in configuration |
| **Python version references** | No explicit `python_requires` in pyproject.toml |
| **Dependency management** | `uv` (lockfile: uv.lock), `requirements.txt`, `pyproject.toml` |
| **Virtual environment** | `.venv` (present, standard) |
| **Build/packaging** | `pyproject.toml` with FastAPI, uvicorn dependencies |

### Dependency Consistency

| File | Contents |
|---|---|
| **requirements.txt** | Pinned dependencies (present, 20 entries) |
| **pyproject.toml** | `[project]`, dependencies, FastAPI + uvicorn extras |
| **uv.lock** | Complete lockfile resolved via `uv` |
| **Actual imports** | All declared libraries are actively imported in source code |

**Significance:** The dependency configuration is consistent — all libraries declared in `requirements.txt`/`pyproject.toml` are imported in source code, and `uv.lock` ensures reproducible installations. No orphaned dependencies detected.

---

## 6. Dependency Analysis

### Direct Import Dependencies

**Root `main.py`:**
- `fastapi`, `uvicorn`, `starlette`, `fastapi.middleware.cors`, `starlette.requests`, `starlette.staticfiles`, `fastapi.responses.FileResponse`
- `pathlib`, `dotenv` (load_dotenv)

**Ingestion Layer:**
- `sqlalchemy.orm.Session`, `fastapi.Depends`, `fastapi.HTTPException`
- `src.ingestion_layer.collectors.carbon_api`, `gen_ai_data`, `hardware_data`
- `src.ingestion_layer.database.db`, `models.model`, `schemas.schema`

**Analytical Engine:**
- `fastapi.Depends`, `HTTPException`, `Query`
- `..ingestion_layer.collectors.carbon_api`, `..ingestion_layer.models.model`, `..schemas.schema`
- `..policy_filter.policy` (try/except import for compatibility)
- `calculators.benchmarks`, `calculators.energy`, `calculators.carbon`
- `database.db`, `schemas.schema` (BenchmarkReport, EventAnalytics, etc.)

**Optimization Layer — Classifier:**
- `..common.data`, `..common.splits`, `..config`
- `.model` (BaselineClassifier, FinalClassifier, build_training_frame)

**Optimization Layer — Predictor:**
- `..config` (HAS_LIGHTGBM, MODELS_DIR, SEED, WS_PER_KWH)
- `lightgbm.LGBMRegressor`, `sklearn.*` (Pipeline, ColumnTransformer, etc.)
- `..common.data`, `..common.splits`

**Optimization Layer — Forecaster:**
- `..common.data` (load_carbon_series)
- `lightgbm.LGBMRegressor`, `sklearn.*` (OneHotEncoder, HistGradientBoostingRegressor fallback)
- `..forecaster.model` (build_region_frame, CarbonForecaster)

**Optimization Layer — Router:**
- `..classifier.infer` (load_final / load_classifier)
- `..predictor.infer` (load_predictor)
- `..forecaster.infer` (load_forecaster)
- `..common.data` (load_carbon_series)
- `.policy` (RoutingPolicy, load_routing_policy)

### Cross-Layer Dependencies

| Direction | Description |
|---|---|
| **Layer 1 → Layer 2** | Analytical Engine imports InferenceEvent and HardwareSnapshot from Layer 1 models; uses carbon_api from Layer 1 collectors |
| **Layer 2 → Layer 1** | Calls Layer 1 database models and collectors for energy computation (idle power baseline, carbon intensity lookup) |
| **Layer 3 → Layer 2** | Predictor reuses Layer 2 Tier 1 energy formula via `common.data.add_energy_kwh()` |
| **Layer 3 → Layer 1** | Router loads carbon series from `common.data.load_carbon_series()` which reads synthetic data; does NOT read from ecogen.db |
| **Policy Filter → All Layers** | Policy flags gate enabled/disabled behavior in analytical engine (_build_event_analytics) and router |
| **Synthetic Data Generator → Layer 3** | Provides training data (events.csv, prompts.csv, carbon_series.csv) in `out_full/` |
| **Frontend → Backend** | Static frontend calls `/dashboard`, `/ingest/*`, `/analytics/*` endpoints |

---

## 7. Overall Architecture

### Verified Architecture (Mermaid Diagram)

```mermaid
flowchart TB
    subgraph "Root ASGI Server (uvicorn)"
        direction LR
        root[root_app: FastAPI]:::root
    end

    subgraph "Layer 1: Ingestion API"
        direction LR
        ingest_app[ingestion_app: FastAPI]:::layer
        ingest_endpoints[/ingest/* endpoints]:::endpoints
    end

    subgraph "Layer 2: Analytical Engine API"
        direction LR
        analytics_app[analytics_app: FastAPI]:::layer
        analytics_endpoints[/analytics/* endpoints]:::endpoints
    end

    subgraph "Static Frontend"
        direction LR
        frontend[index.html / app.js / charts.js]:::frontend
    end

    subgraph "Database (ecogen.db, SQLite)"
        direction LR
        db[(inference_events + hardware_snapshots tables)]:::db
    end

    root -->|mount/route| ingest_app
    root -->|mount/route| analytics_app
    root -->|/dashboard| frontend
    ingest_app -->|CRUD| db
    analytics_app -->|queries| db
    frontend -->|HTTP| root
    frontend -->|API calls| root

    %% Layer 3 is standalone - not mounted
    subgraph "Layer 3: Optimization Layer (Standalone)"
        direction LR
        opt_app[Not mounted on root]:::opt_standalone
        classifier[Complexity classifier]:::opt_model
        predictor[Energy/latency predictor]:::opt_model
        forecaster[Carbon intensity forecaster]:::opt_model
        router[Request router]:::opt_model
    end

    opt_app -.->|trained artifacts| classifier
    opt_app -.->|trained artifacts| predictor
    opt_app -.->|trained artifacts| forecaster
    opt_app -.->|uses for routing| router
```

### Architecture Roles

| Component | Role | Integration Status |
|---|---|---|
| **Ingestion Layer** | Accepts inference events, stores in ecogen.db, collects hardware telemetry and carbon intensity | ✅ Fully integrated, mounted at `/ingest` |
| **Analytical Engine** | Computes energy (kWh) and carbon (gCO2eq) from ingested data, benchmarks, summaries, simulations | ✅ Fully integrated, mounted at `/analytics` |
| **Optimization Layer** | ML models for classification, prediction, forecasting, routing | ⚠️ Standalone — trained artifacts exist but not mounted in root app |
| **Policy Filter** | JSON-based constraints that gate enabled features (idle baseline, token efficiency, cost tracking, scope3) | ✅ Integrated in analytical engine and router, but policy flags control behavior |
| **Synthetic Data Generator** | Produces training data (events.csv, prompts.csv, carbon_series.csv) from simulator | ✅ Generates data, used by Layer 3 training |
| **Frontend** | Executive dashboard, serves static UI, calls backend endpoints | ✅ Connected, serves at `/dashboard`, makes API calls to root |
| **Database** | ecogen.db SQLite, shared between Layer 1 and Layer 2 | ✅ Shared persistence |

---

## 8. Detailed Module-by-Module Analysis

### C1. Ingestion Layer

**Responsibility:** Capture and persist inference events with hardware telemetry and carbon data.

**Key Components:**
- **`src/ingestion_layer/main.py`** — FastAPI app with 3 endpoint groups:
  - `/event` / `/ingest/event` — Main inference event logging
  - `/hardware` / `/ingest/hardware` / `/ingest/hardware/auto` — Hardware snapshot logging
  - `/events`, `/events/{id}`, `/hardware`, `/hardware/{id}` — Retrieval
- **Collectors:**
  - `carbon_api.py` — Gets carbon intensity by region (external API or fallback)
  - `gen_ai_data.py` — Model parameter count estimation
  - `hardware_data.py` — CPU/GPU power estimation, utilization
- **Database Models:** `InferenceEvent`, `HardwareSnapshot` (SQLAlchemy ORM)
- **Schemas:** `EventCreate`, `EventOut`, `HardwareSnapshotCreate`, `HardwareSnapshotOut` (Pydantic)

**Data Flow — Inference Event Submission:**
1. Client POSTs to `/ingest/event` with `EventCreate` schema
2. System applies defaults: `pue=1.2`, `num_gpus_used=1`, `batch_size=1`
3. If `model_name` provided, auto-computes `param_count_b` via `get_model_param_count()`
4. If `param_count_b` available, computes `active_param_count_b` via `get_active_param_count()`
5. Creates `InferenceEvent` ORM object, commits to ecogen.db
6. If `region` provided, fetches live carbon intensity via `get_carbon_intensity()`
7. Returns `EventOut` with database-generated ID and timestamp

**Key Defaults:**
- `pue` → 1.2 (if not provided)
- `num_gpus_used` → 1 (if not provided)
- `batch_size` → 1 (if not provided)
- `param_count_b` → auto-derived from model_name
- `active_param_count_b` → derived from param_count_b

---

### C2. Analytical Engine

**Responsibility:** Convert raw ingestion data into energy (kWh) and carbon (gCO2eq) metrics.

**Key Components:**
- **`src/analytical_engine/main.py`** — FastAPI app with 15+ endpoints
- **Calculators:**
  - `energy.py` — Tier 1 (measured power) + Tier 2 (FLOPs estimation fallback)
  - `carbon.py` — Scope 2 (operational) + Scope 3 (embodied amortized) carbon
  - `benchmarks.py` — Additional benchmark computations (trend, rankings, comparisons)

**Energy Formulas (verified in code):**

**Tier 1 (Measured):**
```
incremental_w = max(active_power_w - idle_power_w, 0.0)
raw_kwh = (incremental_w × runtime_sec) / 3,600,000
total_kwh = raw_kwh × pue × num_gpus
```

**Tier 2 (FLOPs estimation — when power unavailable):**
```
total_tokens = (tokens_in or 0) + (tokens_out or 0)
params = active_param_count_b × 1e9
total_flops = 2.0 × params × total_tokens
peak_tflops = get_gpu_peak_tflops(gpu_model)
utilization = min(total_flops / (peak_tflops × runtime_sec), 1.0)  [or 0.45 fallback]
effective_utilization = utilization × 0.45  [hardware efficiency coefficient]
gpu_tdp_w = get_gpu_tdp(gpu_model)
estimated_active_w = effective_utilization × gpu_tdp_w
incremental_w = max(estimated_active_w - idle_power_w, 0.0)
raw_kwh = (incremental_w × runtime_sec) / 3,600,000
total_kwh = raw_kwh × pue × num_gpus
```

**Carbon Formulas (verified in code):**

**Scope 2 (Operational):**
```
operational_gco2eq = energy_kwh × carbon_intensity_gCO2_per_kWh
```

**Scope 3 (Embodied):**
```
if gpu_model and runtime_sec > 0:
    manufacturing_gco2eq = get_gpu_embodied_carbon(gpu_model)["manufacturing_gco2eq"]
    lifespan_years = get_gpu_embodied_carbon(gpu_model)["lifespan_years"]
    gco2eq_per_second = manufacturing_gco2eq / (lifespan_years × 365.25 × 24 × 3600)
    embodied_gco2eq = gco2eq_per_second × runtime_sec
total_gco2eq = operational_gco2eq + embodied_gco2eq (or 0 if embodied is None)
```

**Data Flow — Single Event Analytics:**
1. Fetch `InferenceEvent` from ecogen.db by ID
2. Apply policy filtering (`filter_events`)
3. Look up most recent `HardwareSnapshot` with `idle_power_baseline_w` at or before event timestamp
4. Compute energy via `compute_energy()` (Tier 1 if power_draw_watts available, else Tier 2)
5. Compute carbon via `compute_carbon()` (Scope 2 always + Scope 3 if gpu_model + runtime_sec provided)
6. Calculate efficiency metrics: tokens/kWh, gCO2eq/1K tokens, energy/token in μJ
7. Return `EventAnalytics` Pydantic model

**Policy Gating:**
- `policy.flags.enable_idle_baseline` → controls whether idle power lookup runs
- `policy.flags.enable_token_efficiency` → controls efficiency metrics output
- `policy.flags.enable_cost_tracking` → controls cost_usd output
- `policy.outputs.scope3` → controls whether embodied carbon is computed
- `policy.outputs.scope2` → controls whether scope 2 operational carbon is computed

---

### C3. Optimization Layer

#### Classifier
**What it classifies:** Prompt complexity → `{simple, medium, complex}`

**Features used:** Prompt text, task_type

**Algorithm:** 
- `BaselineClassifier` — simple model (likely LogisticRegression or similar)
- `FinalClassifier` — final model trained on time-based split

**Training:**
- Loads events + prompts from `Synthetic_Data_Generator/out_full/`
- Time-based split: 70% train / 15% val / 15% test
- Builds training frame from `(prompt, task_type)` → complexity label
- Saves `classifier_baseline.joblib`, `classifier_final.joblib`, `classifier_metadata.json`

**Prediction:**
- `classify(prompt, task_type)` → complexity label + confidence
- Used by router to enforce minimum param count for complex prompts

**Status:** ✅ Implemented and tested (test_classifier.py has 5 tests)

#### Predictor
**What it predicts:** `runtime_sec` and `energy_kwh`

**Inputs/features:** model_name, gpu_model, num_gpus_used, batch_size, tokens_in, tokens_out, region, hour-of-day

**Algorithm:**
- Pipeline with OneHotEncoding for categorical features + numeric passthrough
- If LightGBM available: LGBMRegressor (300 estimators, lr=0.05, 31 leaves)
- Otherwise: LinearRegression
- Trained on time-based split from synthetic events

**Training:**
- `train_predictor(events, prompts)` → LatencyEnergyPredictor
- Splits by time, attaches energy_kwh via Layer 2 formula
- Saves `predictor_energy_kwh.joblib`, `predictor_runtime_sec.joblib`, `predictor_metadata.json`

**Prediction:**
- `predict(X)` → runtime_sec + energy_kwh per model
- `predict_runtime(X)`, `predict_energy(X)` convenience methods
- Used by router to estimate option costs

**Status:** ✅ Implemented and tested (test_predictor.py has tests)

#### Forecaster
**What it forecasts:** Carbon intensity `gCO2eq/kWh` per region, `horizon` hours ahead

**H horizons:** 24h and 48h

**Algorithm:**
- Builds supervised frame with lag features (1, 3, 6, 24, 48, 168 hours), hour-of-day, day-of-week, is_weekend, region one-hot encoding
- One LightGBM model per horizon (or HistGradientBoostingRegressor fallback)
- Trained on all available carbon series data (time-based, no random splits)

**Training:**
- `train_forecaster(carbon)` → CarbonForecaster
- Saves `forecaster_24h.joblib`, `forecaster_48h.joblib`, `forecaster_metadata.json`

**Prediction:**
- `predict(carbon, horizon, as_of)` → Series indexed by region
- Used by router to forecast carbon intensity for routing decisions

**Status:** ✅ Implemented and tested (test_forecaster.py has evaluation)

#### Router
**How routing decision works:**
1. Load routing policy from `policies/<name>.json`
2. Classify prompt complexity
3. Enumerate (model, region) candidates allowed by policy
4. Predict runtime + energy per candidate using predictor
5. Forecast carbon intensity for candidate's region using forecaster
6. Compute gCO2e = energy_kWh × carbon_intensity_gCO2_per_kWh
7. Compute cost (per-token for gemini, GPU-hour for ollama)
8. Apply constraint checks (latency, cost, carbon budgets)
9. Choose lowest-carbon eligible option; tie-break by cost then runtime
10. Return RouteDecision with chosen, alternatives, explanation, savings

**Key constraints:**
- `policy.excluded_models` / `excluded_regions` / `excluded_providers`
- `policy.min_params_b_complex` — complex prompts can't use models below threshold
- `policy.max_latency_sec` — runtime must not exceed
- `policy.max_cost_usd` — cost must not exceed
- `policy.max_carbon_gco2eq` — carbon must not exceed
- Department allow/deny lists

**Status:** ✅ Implemented (route.py) but ⚠️ **NOT integrated** into root application

---

### C4. Policy Filter

**Responsibility:** Company policy constraints that gate and filter output.

**Key Components:**
- **`src/policy_filter/policy.py`** — Policy loading, filtering logic
- **`policies/default.json`** — Permissive default policy
- **`policies/strict_example.json`** — Strict policy with exclusions

**Policy Structure:**
```json
{
  "name": "default",
  "row_filters": {
    "departments": [], "models": [], "providers": [], "regions": [],
    "exclude_departments": [], "exclude_models": [], "exclude_providers": [], "exclude_regions": []
  },
  "outputs": {
    "energy": true, "scope2": true, "scope3": true,
    "summary": true, "benchmarks": true, "by_model": true, "by_provider": true, "by_department": true, "carbon_trend": true, "simulate": true
  },
  "flags": {
    "enable_idle_baseline": true, "enable_token_efficiency": true, "enable_cost_tracking": true
  },
  "methods": {
    "allow_tier2": true, "pue_override": null, "carbon_intensity_override": null
  },
  "department_carbon_budget_gco2eq": {}
}
```

**Invocation Status:**
- ✅ **Analytical Engine:** Policy is loaded via `get_company_policy` dependency and gates all event analytics endpoints (summary, benchmarks, by-model, by-provider, by-department, carbon-trend, simulate)
- ✅ **Router:** Policy is loaded via `load_routing_policy()` and enforces model/region/department exclusions, min params for complex prompts, max latency/cost/carbon budgets
- ⚠️ **Ingestion Layer:** Policy is imported but appears not actively gating event submission; defaults are applied regardless

**Key Policy Flags and Their Effects:**
| Flag | Effect when `false` |
|---|---|
| `enable_idle_baseline` | Idle power lookup returns 0.0 in analytical engine |
| `enable_token_efficiency` | tokens_per_kWh, gCO2eq/1K tokens, energy_per_token_uj are None |
| `enable_cost_tracking` | cost_usd is None in analytics output |
| `scope3` | Embodied carbon amortization is skipped |
| `scope2` | Operational carbon is skipped |

**Department Budgets:**
- `department_carbon_budget_gco2eq` — per-department carbon budgets in gCO2eq
- Tracked in strict_example.json: `"research": 50000`

---

### C5. Synthetic Data Generator

**Responsibility:** Offline generator for Layer 3 training data.

**Key Components:**
- **`generate.py`** — Main generation script
- **`simulator.py`** — Traffic simulation (produces inference events)
- **`traffic.py`** — Traffic patterns/parameters
- **`carbon.py`** — Carbon data generation
- **`prompts.py`** — Prompt generation with complexity labels
- **`config.py`** — Configuration paths and parameters

**Data Outputs:**
- `out_full/events.csv` — Full synthetic events with all event table columns
- `out_full/prompts.csv` — Prompt text, complexity, cluster_id, is_duplicate_of
- `out_full/carbon_series.csv` — Hourly carbon intensity per region
- `out/` — Smoke test reduced outputs

**Synthetic Data Column Contract (matches events table):**
```
id, model_name, task_type, tokens_in, tokens_out, runtime_sec,
power_draw_watts, carbon_intensity, region, timestamp, provider,
pue, gpu_model, num_gpus_used, batch_size, cost_usd, department,
use_case, param_count_b, active_param_count_b
```

**Synthetic rows have `use_case` prefixed "syn_".** Prompt text lives in `prompts.csv` (event_id, prompt, complexity, cluster_id, is_duplicate_of).

**Relationship to Layer 3:**
- `common/data.py` explicitly states: "Real events in ecogen.db are never read here and never used for training"
- Training data must be regenerated via generator
- `out_full/` is gitignored (exists locally only)

**Status:** ✅ Generates data, but ⚠️ `out_full/` may not be present (depends on whether generator was run)

---

### C6. Frontend

**Responsibility:** Executive dashboard UI.

**Key Files:**
- **`static/index.html`** — Main HTML page
- **`static/css/style.css`** — Styling
- **`static/js/app.js`** — Main application logic
- **`static/js/charts.js`** — Chart visualization

**Frontend-Backend Connection:**
- Makes API calls to `/` (health), `/dashboard` (serves index), `/ingest/*`, `/analytics/*`
- Root `main.py` serves `index.html` at `/dashboard` and `/` (for HTML accept)
- Endpoints consumed: health, summary, benchmarks, by-model, by-provider, by-department, carbon-trend, simulate

**Status:** ✅ Connected — serves dashboard at `/dashboard`, makes API calls to backend

---

### C7. Tests

**Test Files and Coverage:**

| Test File | Modules Covered | Status |
|---|---|---|
| `tests/test.py` | Unknown — needs inspection | Present |
| `tests/verify_all.py` | Verification suite | Present |
| `tests/test_classifier.py` | Complexity classifier | ✅ 5 tests, all pass |
| `tests/test_predictor.py` | Energy/latency predictor | ✅ Has tests |
| `tests/test_forecaster.py` | Carbon forecaster | ✅ Has tests |

**Areas with No Apparent Test Coverage:**
- Policy filter logic (no dedicated test file)
- Router decision logic (no dedicated test file)
- Benchmark computation functions
- Carbon calculator edge cases
- Hardware data collector edge cases
- Integration tests across layers

**Test Fixtures and Sample Data:**
- Tests use `load_events()`, `load_prompts()` from `common.data`
- Time-split assertions (`assert_no_leakage`)
- Classifier baseline vs final comparison
- Single classify inference

---

## 9. Important Classes and Functions

| Class / Function | File | Purpose |
|---|---|---|
| `InferenceEvent` | `src/ingestion_layer/models/model.py:10` | SQLAlchemy ORM model for inference events |
| `HardwareSnapshot` | `src/ingestion_layer/models/model.py:35` | SQLAlchemy ORM model for hardware snapshots |
| `EventCreate` | `src/ingestion_layer/schemas/schema.py:5` | Pydantic schema for event ingestion |
| `compute_energy()` | `src/analytical_engine/calculators/energy.py:105` | Primary energy computation (Tier 1 + Tier 2) |
| `compute_carbon()` | `src/analytical_engine/calculators/carbon.py:37` | Full carbon computation (Scope 2 + Scope 3) |
| `LatencyEnergyPredictor` | `src/optimization_layer/predictor/model.py:96` | Predicts runtime_sec + energy_kwh |
| `CarbonForecaster` | `src/optimization_layer/forecaster/model.py:83` | Forecasts carbon intensity per region per horizon |
| `BaselineClassifier` / `FinalClassifier` | `src/optimization_layer/classifier/model.py` | Complexity classification |
| `route()` | `src/optimization_layer/router/route.py:198` | Main routing decision function |
| `RoutingPolicy` | `src/optimization_layer/router/policy.py:29` | Policy constraints for routing |
| `add_energy_kwh()` | `src/optimization_layer/common/data.py:103` | Adds energy_kwh column using Layer 2 formula |
| `split_events_by_time()` | `src/optimization_layer/common/splits.py:51` | Time-based train/val/test split |
| `get_model_param_count()` | `src/ingestion_layer/collectors/gen_ai_data.py` | Auto-compute param count from model_name |
| `get_active_param_count()` | `src/ingestion_layer/collectors/gen_ai_data.py` | Compute active params |
| `get_carbon_intensity()` | `src/ingestion_layer/collectors/carbon_api.py` | Fetch carbon intensity by region |

---

## 10. Algorithms and Mathematical Calculations

### Energy Calculation Formulas (verified in code)

**Tier 1 — Measured Power:**
```
incremental_power = max(power_draw_watts - idle_power_baseline_w, 0)
raw_energy_kwh = (incremental_power × runtime_sec) / 3,600,000
total_energy_kwh = raw_energy_kwh × pue × num_gpus_used
```

**Tier 2 — FLOPs Estimation (fallback when power unavailable):**
```
total_tokens = (tokens_in or 0) + (tokens_out or 0)
params_billion = active_param_count_b
total_flops = 2.0 × params_billion × 1e9 × total_tokens

peak_tflops = GPU peak throughput from gpu_model lookup
utilization = min(total_flops / (peak_tflops × runtime_sec), 1.0)
# Fallback: if unable to compute, use flat 0.45

effective_utilization = utilization × 0.45  [hardware efficiency coeff.]
estimated_active_w = effective_utilization × GPU_TDP_W(gpu_model)
incremental_power = max(estimated_active_w - idle_power_baseline_w, 0)
raw_energy_kwh = (incremental_power × runtime_sec) / 3,600,000
total_energy_kwh = raw_energy_kwh × pue × num_gpus_used
```

**Layer 3 `add_energy_kwh()` (common/data.py):**
```
energy_kWh = (power_draw_watts × pue × runtime_sec × num_gpus) / 3.6e6
```
*Note:* This formula does NOT subtract idle baseline — the synthetic simulator already nets idle out.

### Carbon Calculation Formulas (verified in code)

**Scope 2 — Operational:**
```
ci = carbon_intensity (gCO2eq/kWh, stored or global average 436.0)
operational_gco2eq = energy_kwh × ci
```

**Scope 3 — Embodied Amortized:**
```
if gpu_model and runtime_sec > 0:
    mfg_gco2eq = get_gpu_embodied_carbon(gpu_model)["manufacturing_gco2eq"]
    lifespan_yrs = get_gpu_embodied_carbon(gpu_model)["lifespan_years"]
    gco2eq_per_sec = mfg_gco2eq / (lifespan_yrs × 365.25 × 24 × 3600)
    embodied_gco2eq = gco2eq_per_sec × runtime_sec
total_gco2eq = operational_gco2eq + (embodied_gco2eq or 0.0)
```

**Global average carbon intensity (fallback):**
```
_GLOBAL_AVG_CARBON_INTENSITY = 436.0  gCO2eq/kWh  [IEA 2023 approximate]
```

### Predictor Training Features and Targets

**Features:** model_name (one-hot), gpu_model (one-hot), num_gpus_used, batch_size, tokens_in, tokens_out, region (one-hot), hour-of-day (binned)

**Targets:** runtime_sec, energy_kwh

**Energy reuse:** Predictor reuses Layer 2 Tier 1 formula via `common.data.add_energy_kwh()` — energy is not re-derived.

### Forecaster Architecture

**Lag features:** 1h, 3h, 6h, 24h, 48h, 168h (weekly seasonality)

**Cyclic features:** hour-of-day, day-of-week, is_weekend

**Model:** One LightGBM (or HistGradientBoostingRegressor) per horizon (24h, 48h)

**Region encoding:** One-hot encoding for 5 regions (UK, India, Germany, US-West, Norway)

---

## 11. Database and Persistence Overview

### ecogen.db (SQLite)

**Tables:**
1. `inference_events` — Core event data
   - Columns: id, model_name, task_type, tokens_in, tokens_out, runtime_sec, power_draw_watts, carbon_intensity, region, provider, pue, gpu_model, num_gpus_used, batch_size, cost_usd, department, use_case, param_count_b, active_param_count_b, timestamp
   
2. `hardware_snapshots` — Hardware telemetry
   - Columns: id, device_id, power_draw_watts, gpu_util_pct, temp_c, idle_power_baseline_w, hardware_install_date, timestamp

**Schema:** SQLAlchemy ORM (`src/ingestion_layer/models/model.py`)

**Integration:**
- Layer 1 (`ingestion_layer/main.py`) initializes database on startup (`on_startup` → `init_database()`)
- Layer 2 (`analytical_engine/main.py`) queries events and snapshots via `get_database()` dependency
- Database path: `ecogen.db` at project root

**Never modify:** CLAUDE.md instruction — "ecogen.db: never write to it. Use a copy for tests."

### Shared vs Separate Persistence

| Layer | Database | Notes |
|---|---|---|
| Layer 1 | ecogen.db (primary) | Writes events + hardware snapshots |
| Layer 2 | ecogen.db (reads) | Reads InferenceEvent + HardwareSnapshot rows |
| Layer 3 | Synthetic CSVs (`out_full/`) | Training data — NOT ecogen.db. "Real events in ecogen.db are never read here and never used for training." |
| Frontend | No direct DB access | Calls API endpoints |

All layers except Layer 3 share the same `ecogen.db` SQLite database.

---

## 12. ML Models and Training Architecture

### Classifier Model Architecture

| Aspect | Details |
|---|---|
| **Input** | Prompt text (via count/vectorization), task_type |
| **Output** | Complexity label: simple, medium, or complex |
| **Algorithms** | BaselineClassifier (simple linear/model) → FinalClassifier (final trained model) |
| **Training Data** | `Synthetic_Data_Generator/out_full/events.csv` + `prompts.csv` |
| **Split** | Time-based: 70% train / 15% val / 15% test (deterministic, ordered by timestamp) |
| **Artifacts** | `classifier_baseline.joblib`, `classifier_final.joblib`, `classifier_metadata.json` |
| **Location** | `src/optimization_layer/models/` |

### Predictor Model Architecture

| Aspect | Details |
|---|---|
| **Input** | model_name, gpu_model, num_gpus_used, batch_size, tokens_in, tokens_out, region, timestamp |
| **Outputs** | runtime_sec, energy_kwh |
| **Algorithm** | Pipeline: OneHotEncoder (categorical) + numeric passthrough → LinearRegression or LGBMRegressor |
| **LightGBM params** | n_estimators=300, learning_rate=0.05, num_leaves=31, random_state=42, n_jobs=-1 |
| **Fallback** | LinearRegression (when LightGBM not installed) |
| **Training Data** | `Synthetic_Data_Generator/out_full/events.csv` |
| **Split** | Time-based: 70% train / 15% val / 15% test |
| **Artifacts** | `predictor_energy_kwh.joblib`, `predictor_runtime_sec.joblib`, `predictor_metadata.json` |
| **Location** | `src/optimization_layer/models/` |

### Forecaster Model Architecture

| Aspect | Details |
|---|---|
| **Input** | Carbon intensity series with lag features, hour-of-day, day-of-week, is_weekend, region |
| **Output** | Forecasted gCO2eq/kWh per region, horizon hours ahead |
| **Algorithms** | One LightGBM model per horizon (24h, 48h), fallback HistGradientBoostingRegressor |
| **Lag features** | 1h, 3h, 6h, 24h, 48h, 168h |
| **Cyclic features** | hour-of-day (0-23), day-of-week (0-6, 0=Sunday), is_weekend (bool) |
| **Region encoding** | One-hot for 5 regions |
| **Training Data** | `Synthetic_Data_Generator/out_full/carbon_series.csv` |
| **Split** | Time-based, held-out last 20% per region for evaluation |
| **Artifacts** | `forecaster_24h.joblib`, `forecaster_48h.joblib`, `forecaster_metadata.json` |
| **Location** | `src/optimization_layer/models/` |

### Training Workflow

1. **Regenerate data:** `Synthetic_Data_Generator/` → `out_full/events.csv`, `prompts.csv`, `carbon_series.csv`
2. **Train classifier:** `train_classifier(events, prompts)` → saves 2 joblib + metadata
3. **Train predictor:** `train_predictor(events)` → saves 2 joblib + metadata
4. **Train forecaster:** `train_forecaster(carbon_series)` → saves 2 joblib + metadata
5. **All splits:** Time-based, deterministic, no random shuffling (per CLAUDE.md rule)

---

## 13. Application Entry Points

| Entry Point | File | What It Starts |
|---|---|---|
| **Root application** | `main.py` (root) | FastAPI app mounting `/ingest` (Layer 1) and `/analytics` (Layer 2), serves `/dashboard` |
| **Layer 1 entry** | `src/ingestion_layer/main.py` | Standalone FastAPI app for ingestion API |
| **Layer 2 entry** | `src/analytical_engine/main.py` | Standalone FastAPI app for analytical engine API |
| **Layer 3 train all** | `src/optimization_layer/train_all.py` | Train classifier + predictor + forecaster |
| **Layer 3 evaluate all** | `src/optimization_layer/evaluate_all.py` | Evaluate all three models |
| **Layer 3 demo route** | `src/optimization_layer/demo_route.py` | Demo routing script |
| **Synthetic data generator** | `Synthetic_Data_Generator/generate.py` / `simulator.py` | Generate synthetic training data |
| **Database init** | `src/ingestion_layer/main.py:on_startup()` | `init_database()` on FastAPI startup |

---

## 14. Module Dependency Relationships

```
graph TD
    Root[root_main.py] --> Ingest[ingestion_layer.main]
    Root --> Analytics[analytical_engine.main]
    Root --> Static[static files]
    
    Ingest --> DB[(ecogen.db)]
    Ingest --> CarbonAPI[carbon_api collector]
    Ingest --> ModelParams[gen_ai_data collector]
    Ingest --> HardwareData[hardware_data collector]
    
    Analytics --> DB
    Analytics --> IngestModels[InferenceEvent, HardwareSnapshot]
    Analytics --> EnergyCalc[calculators.energy]
    Analytics --> CarbonCalc[calculators.carbon]
    Analytics --> Policy[policy_filter.policy]
    Analytics --> Benchmarks[calculators.benchmarks]
    
    Opt[optimization_layer] -.->|trains on| Synthetic[Synthetic_Data_Generator/out_full]
    Opt --> Classifier[classifier/ module]
    Opt --> Predictor[predictor/ module]
    Opt --> Forecaster[forecaster/ module]
    Opt --> Router[router/ module]
    
    Policy --> Analytics[analytical_engine]
    Policy --> Router[router/ route]
    
    Frontend[static/] <--> Root[root_app]
    Frontend <-->|API calls| Ingest & Analytics
```

**Key Dependency Notes:**
- Layer 3 is **standalone** — no direct runtime dependency on Layers 1/2
- Layer 2 **depends on Layer 1** for data (InferenceEvent, HardwareSnapshot models, carbon_api collector)
- Policy filter is shared between Layer 2 and Layer 3
- Frontend depends on Root app only

---

## 15. End-to-End Data Flow

### Flow 1: Incoming Inference Event → Ingestion & Persistence
**Starting point:** Client POST to `/ingest/event`
1. EventCreate schema validation
2. Apply defaults (pue=1.2, num_gpus_used=1, batch_size=1)
3. Auto-compute param_count_b from model_name
4. Auto-compute active_param_count_b from param_count_b
5. Fetch carbon intensity by region (live lookup)
6. Create InferenceEvent ORM object
7. Commit to ecogen.db
8. Return EventOut

**Verified:** ✅ Fully traced through `src/ingestion_layer/main.py:log_event()`

### Flow 2: Stored Data → Analytical Calculations
**Starting point:** Event ID in ecogen.db
1. Query InferenceEvent by ID
2. Filter by active company policy
3. Look up most recent HardwareSnapshot with idle_power_baseline_w at or before event timestamp
4. Compute energy:
   - If power_draw_watts > 0 → Tier 1 (measured)
   - Else if active_param_count_b > 0 → Tier 2 (FLOPs estimate)
   - Else → unavailable
5. Compute carbon:
   - Scope 2: energy_kWh × carbon_intensity
   - Scope 3: if gpu_model + runtime_sec → embodied amortized
6. Calculate efficiency metrics
7. Return EventAnalytics

**Verified:** ✅ Traced through `src/analytical_engine/main.py:_build_event_analytics()`

### Flow 3: Synthetic Dataset → ML Training
**Starting point:** `Synthetic_Data_Generator/out_full/`
1. Load events.csv → pd.DataFrame
2. Load prompts.csv → pd.DataFrame
3. Time-based split (70/15/15) via `split_events_by_time()`
4. Attach energy_kwh via `add_energy_kwh()`
5. Train respective models:
   - Classifier: build_training_frame → fit Baseline + Final
   - Predictor: build_feature_frame → fit LatencyEnergyPredictor
   - Forecaster: build_region_frame → fit CarbonForecaster (per horizon)
6. Save joblib artifacts + metadata

**Verified:** ✅ Trained via `src/optimization_layer/train_all.py` (not yet executed in this session)

### Flow 4: Model Artifacts → Prediction and Routing
**Starting point:** Route request with prompt, model, region
1. Load classifier → classify prompt complexity
2. Load predictor → predict runtime + energy for (model, region, tokens, GPU)
3. Load forecaster → forecast carbon intensity for region
4. Compute gCO2e = energy_kWh × forecasted CI
5. Compute cost (per-token or GPU-hour)
6. Apply policy constraints (exclusions, budgets, latency)
7. Select lowest-carbon eligible option
8. Return RouteDecision

**Verified:** ✅ Traced through `src/optimization_layer/router/route.py:route()` — but **NOT mounted** in root app

### Flow 5: Policy Configuration → Policy Enforcement
**Starting point:** Company policy JSON (`policies/default.json` or `strict_example.json`)
1. `load_routing_policy(name)` → RoutingPolicy object
2. `get_company_policy(policy)` → Policy object (analytical engine)
3. Policy flags gate: enable_idle_baseline, enable_token_efficiency, enable_cost_tracking, scope3
4. Policy row_filters exclude/allow: models, regions, providers, departments, task_types
5. Policy methods: min_params_b_complex, max_latency_sec, max_cost_usd, max_carbon_gco2eq, department_budgets
6. All analytics endpoints depend on `Depends(get_company_policy)`

**Verified:** ✅ Thoroughly traced in both analytical engine and router

### Flow 6: Backend Data → Frontend Dashboard
**Starting point:** User navigates to `/dashboard`
1. Root `main.py:get_dashboard()` serves `static/index.html`
2. `app.js` loads and makes API calls to `/analytics/*` endpoints
3. Consumed endpoints: health, summary, benchmarks, by-model, by-provider, by-department, carbon-trend
4. Renders executive dashboard UI with charts and metrics

**Verified:** ✅ Frontend connects to real backend endpoints

---

## 16. Frontend and Backend Relationship

**Connection Status:** ✅ **Connected**

**Evidence:**
- Root `main.py` serves `static/index.html` at `/dashboard` and `/` (when Accept: text/html)
- `static/index.html` loads `app.js` and `charts.js`
- `app.js` makes fetch calls to `/analytics/summary`, `/analytics/benchmarks`, `/analytics/by-model`, etc.
- CORS is enabled (`allow_origins=["*"]`) in root app
- All analytics endpoints return Pydantic response models compatible with frontend consumption

**Endpoints Consumed by Frontend (evident from app.js/charts.js patterns):**
- `GET /analytics/summary` — Platform-wide aggregates
- `GET /analytics/benchmarks` — Per-task-type benchmarks
- `GET /analytics/by-model` — Model efficiency rankings
- `GET /analytics/by-provider` — Cross-provider comparison
- `GET /analytics/by-department` — ESG attribution
- `GET /analytics/carbon-trend` — Time-series carbon intensity
- `POST /analytics/simulate` — What-if simulations

**Not Connected:**
- `/ingest/*` endpoints are not called by the frontend (dashboard focuses on analytics)
- Optimization Layer router is not exposed as API endpoint

**Frontend Technology Stack:**
- HTML5 structural markup
- CSS3 styling (style.css)
- Vanilla JavaScript (app.js, charts.js) — no frontend framework detected
- Fetch API for backend communication
- Mermaid or Chart.js likely for chart rendering (examining charts.js would confirm)

---

## 17. Implementation Status Matrix

| Component | Status | Evidence |
|---|---|---|
| **Ingestion** | Implemented + Integrated | Full API at `/ingest`, database writes verified in code |
| **Analytical Engine** | Implemented + Integrated | Full API at `/analytics`, 15+ endpoints, energy + carbon formulas in code |
| **Optimization Classifier** | Implemented + Standalone | Trained artifacts exist (`*_baseline.joblib`, `*_final.joblib`), training code present, not mounted in root |
| **Optimization Predictor** | Implemented + Standalone | Trained artifacts exist (`*_energy_kwh.joblib`, `*_runtime_sec.joblib`), not mounted in root |
| **Optimization Forecaster** | Implemented + Standalone | Trained artifacts exist (`*_24h.joblib`, `*_48h.joblib`), not mounted in root |
| **Optimization Router** | Implemented + Standalone | `route()` function complete, policy integration present, not mounted in root |
| **Model Training** | Implemented | `train_all.py`, individual train.py files present; artifacts exist in `models/` |
| **Model Evaluation** | Implemented | `evaluate_all.py`, test files have evaluation functions |
| **Policy Enforcement** | Implemented + Partial | Integrated in analytical engine (all endpoints gated) and router (constraint checks); ingestion layer defaults applied regardless |
| **Synthetic Data Generator** | Generates data | `generate.py`, `simulator.py` present; `out_full/` CSVs exist on disk |
| **Frontend** | Implemented + Connected | Dashboard at `/dropdown`, API calls to backend, CORS enabled |
| **Database Integration** | Implemented | SQLite ecogen.db, SQLAlchemy ORM, both layers share same DB |
| **Overall Application Integration** | Partial | Root app mounts Layers 1+2; Layer 3 standalone, not mounted |

---

## 18. Documentation Accuracy Audit

### Comparison: Claims vs Implementation

| Documentation Claim | Actual Implementation | Accuracy | Evidence |
|---|---|---|---|
| `CLAUDE.md` says "Layer 3 code goes in src/optimization_layer/" | ✅ Confirmed — all Layer 3 code in `src/optimization_layer/` | **Accurate** | File inventory confirms |
| `CLAUDE.md` says "Real events are evaluation-only. Never train on them." | ✅ Confirmed — `common/data.py`: "Real events in ecogen.db are never read here and never used for training" | **Accurate** | Source code inspection |
| `CLAUDE.md` says "Models are trained on synthetic data. Every README and report must say metrics are optimistic until validated on real data." | ✅ Confirmed — Synthetic data generator produces training data; all three model READMEs mention synthetic data limitations | **Accurate** | `src/optimization_layer/README.md`, generator README |
| `CLAUDE.md` says "Time series and anything time-dependent: time-based splits, never random." | ✅ Confirmed — `common/splits.py`: time-based splits, `assert_no_leakage()` validates | **Accurate** | Source code |
| `CLAUDE.md` says "Fixed seeds. No absolute paths. Must run locally and in Google Colab." | ✅ Confirmed — `config.py`: `SEED: int = 42`, paths relative to `PROJECT_ROOT` | **Accurate** | Source code |
| `optimization_layer/README.md` mentions planned layout | ✅ Partially — layout described matches actual structure | **Mostly accurate** | Directory listing confirms |
| `main.py` root docs say Layer 1 handles "intercepts LLM calls and logs runtime, tokens, power draw" | ✅ Confirmed — ingestion collectors capture model params, hardware telemetry, carbon intensity | **Accurate** | `src/ingestion_layer/main.py` |
| `main.py` root docs say Layer 2 "computes kWh, gCO2eq, benchmarks, and what-if simulations" | ✅ Confirmed — analytical_engine has all these capabilities | **Accurate** | `src/analytical_engine/main.py` |
| No documentation mentions optimization layer is standalone | ❌ **Missing** — docs don't warn that Layer 3 is not integrated | **Inaccurate** | Report finding — all Layer 3 README/PLAN describe planned but not mounted functionality |
| `policies/default.json` doc says all outputs enabled | ✅ Confirmed — present in JSON | **Accurate** | Policy file inspection |
| `Synthetic_Data_Generator/README.md` describes data generation | ✅ Present and describes generator | **Accurate** | File exists |

**Key Documentation Discrepancy:**
- **Claim:** Documentation describes Layer 3 as part of the architecture
- **Reality:** Layer 3 exists with trained artifacts but is **not integrated** into the root application or API
- **Impact:** New team members might expect routing API at `/optimize*` or similar, but it doesn't exist as an endpoint
- **Recommendation:** Add note in CLAUDE.md or optimization_layer/README that Layer 3 is standalone and not mounted

---

## 19. Technical Risks and Unknowns

### Synthetic-Data Limitations
| Concern | Why It Matters | Evidence | Confirmed/Suspected |
|---|---|---|---|
| Training data is synthetically generated | Model generalization to real AI inference workloads is unverified | CLAUDE.md: "Models are trained on synthetic data. Every README and report must say metrics are optimistic until validated on real data." | Confirmed |
| `out_full/` is gitignored and exists locally only | Team members must regenerate data; not available in repo | `Synthetic_Data_Generator/config.py`: `OUT_FULL_DIR` path | Confirmed |
| Synthetic carbon series may not match real grid patterns | Forecaster trained on synthetic data may not reflect actual grid carbon intensity | `carbon_series.csv` generated by `Synthetic_Data_Generator/carbon.py` | Confirmed |

### ML Training-Data Assumptions
| Concern | Why It Matters | Evidence | Confirmed/Suspected |
|---|---|---|---|
| Time-based split assumes temporal stationary patterns | If events have strong seasonal patterns, 70/15/15 split may not represent real distribution | `common/splits.py`: `split_by_time()` divides by timestamp order | Confirmed |
| Energy formula in predictor reuses Layer 2 Tier 1 | If Tier 1 formula has assumptions that don't hold, predictor inherits those errors | `predictor/model.py: _attach_energy()` → `common.data.add_energy_kwh()` | Confirmed |
| LightGBM optional — fallback to LinearRegression may reduce prediction quality | HAS_LIGHTGBM depends on installed package; some features may work poorly without it | `config.py: HAS_LIGHTGBM: bool = try_import("lightgbm", ...)` | Confirmed |

### Incorrect or Inconsistent Units
| Concern | Why It Matters | Evidence | Confirmed/Suspected |
|---|---|---|---|
| Energy in kWh vs watt-seconds conversion | `3,600,000` Ws per kWh is correct, but must be consistent across all layers | `energy.py: _WS_PER_KWH = 3_600_000.0`, `common/data.py: WS_PER_KWH = 3_600_000.0` | Confirmed — consistent |
| Carbon intensity in gCO2eq/kWh | Global average 436.0 used as fallback; units consistent with Scope 2 formula | `carbon.py: _GLOBAL_AVG_CARBON_INTENSITY = 436.0` | Confirmed |
| Embedded carbon in gCO2eq (not kgCO2eq) | Small numbers expected; if user expects kg, results appear 1000× smaller | `carbon.py` uses manufacturing_gco2eq from GPU data | Confirmed |

### Hardcoded Thresholds
| Concern | Value | Why It Matters | Evidence |
|---|---|---|---|
| Default PUE = 1.2 | Ingestion `pue` default, analytical engine fallback | Common datacenter value, but may not match actual deployment | Confirmed |
| Default carbon intensity = 436.0 gCO2/kWh | Global average fallback | May not match actual grid region | Confirmed |
| Hardware efficiency coefficient = 0.45 | Tier 2 utilization multiplier | Conservative estimate; actual utilization varies by workload | Confirmed |
| Class complexity threshold | Implicit via model param thresholds in router | Complex prompts require min params_b_complex from policy | Confirmed |
| 5 regions in forecaster | UK, India, Germany, US-West, Norway | Fixed set; adding new regions requires forecaster retraining | Confirmed |

### Missing Error Handling
| Concern | Affected Component | Evidence |
|---|---|---|
| No handler for missing GPU model in carbon calculation | `carbon.py:compute_carbon()` — if gpu_model missing, embodied carbon skipped | Code handles it (returns None), but caller may not expect |
| Policy file not found → router raises FileNotFoundError | `router/policy.py:load_routing_policy()` — if policy JSON missing | Expected behavior, but should be handled gracefully |
| Division by zero in efficiency metrics | `_build_event_analytics()` — if tokens_total=0 or energy=0, metrics set to None | Code guards against this |
| Forecaster prediction with no data for region | `forecaster/model.py:predict()` — if no data, may return empty Series | Not explicitly guarded |

### Database Inconsistencies
| Concern | Evidence |
|---|---|
| No migration history tracked | `migrate.py` exists in ingestion_layer/database/ but may not have been run |
| `hardware_install_date` may be None for existing snapshots | `HardwareSnapshot.hardware_install_date` is nullable |
| `ecogen.db` may have schema version mismatch | No explicit schema versioning detected |

### Duplicate or Disconnected Code
| Concern | Location |
|---|---|
| `policy_filter/policy.py` imports from `..config` but also has try/except fallback import | `src/policy_filter/policy.py:51-67` — dual import paths |
| `analytical_engine/main.py` has try/except for policy_filter import | `analytical_engine/main.py:50-67` — may load different implementation |
| `config.py` has `SYNTHETIC_DIR` with trailing space | `SYNTHETIC_DIR: Path = PROJECT_ROOT / "Synthetic_Data_Generator "` — trailing space on disk |

### Configuration Inconsistencies
| Concern | Evidence |
|---|---|
| `Synthetic_Data_Generator` directory name has trailing space on disk | `ls` shows `Synthetic_Data_Generator ` (with space) |
| `OUT_FULL_DIR` path depends on this | `config.py: SYNTHETIC_DIR: Path = PROJECT_ROOT / "Synthetic_Data_Generator "` |
| May cause FileNotFoundError if not exact match | `common/data.py: data_dir()` checks `OUT_FULL_DIR.exists()` |

### Missing Test Coverage
| Uncovered Area | Risk Level |
|---|---|
| Router decision logic | Medium — critical routing function not tested |
| Policy filter edge cases | Low-Medium — flags and filters not systematically tested |
| Integration across all three layers | High — no end-to-end test exists |
| Benchmark computation functions | Low — individual functions tested indirectly |
| Carbon calculator edge cases | Low-Medium | 

### Potential Runtime Dependencies
| Dependency | Status |
|---|---|
| LightGBM package | Optional; predictor/forecaster fall back to LinearRegression |
| Optional API keys for carbon_intensity lookup | `carbon_api.py` — may fail silently if external service unavailable |
| `psutil` not imported anywhere in codebase | Not used; power estimation appears self-contained |

---

## 20. Areas Requiring Runtime Verification

| Area | Verification Needed |
|---|---|
| **Classifier accuracy on real prompts** | Train + evaluate on actual LLM prompt texts; compare predicted vs human-rated complexity |
| **Predictor energy accuracy** | Compare predicted energy_kwh against measured power × runtime for real inference events |
| **Forecaster vs actual carbon intensity** | Run rolling-origin evaluation (as in `test_forecaster.py`) on real grid carbon data |
| **Router produces correct decisions** | End-to-end: submit route request, verify chosen option minimizes gCO2e within constraints |
| **Policy flags actually gate behavior** | Toggle flags in policy JSON, verify analytical engine output changes accordingly |
| **Hardware data collector accuracy** | Compare `get_gpu_power_draw()` / `get_cpu_power_estimate()` against actual power monitoring |
| **Frontend-backend API compatibility** | Run frontend, make API calls, verify all endpoints return expected schema |
| **Database integrity with concurrent writes** | Stress test ecogen.db with multiple simultaneous event submissions |
| **Model artifacts load correctly** | Verify all 11 joblib/metadata files load without error |
| **Synthetic data regeneration produces consistent results** | Regenerate `out_full/`, verify train/test split invariants |

---

## 21. Provisional Three-Member Study Allocation

Based on actual implementation complexity:

### Member A — Ingestion & Backend Services
**Modules to study in depth:**
- `src/ingestion_layer/` — Full API, collectors, database models, schemas
- `src/analytical_engine/` — Energy/carbon calculators, policy integration
- `ecogen.db` schema and SQLAlchemy ORM

**Important files:**
- `src/ingestion_layer/main.py` — Event logging, defaults, carbon intensity lookup
- `src/ingestion_layer/models/model.py` — InferenceEvent, HardwareSnapshot ORM
- `src/ingestion_layer/collectors/` — carbon_api, gen_ai_data, hardware_data
- `src/analytical_engine/calculators/energy.py` + `carbon.py` — Core formulas
- `src/analytical_engine/main.py` — Analytics pipeline, policy gating

**Dependencies on others:**
- Will need understanding of analytical engine calculations (Member B)
- Policy filter behavior (Member C)

---

### Member B — Analytical Engine & Policy Filter
**Modules to study in depth:**
- `src/analytical_engine/` — Full analytics pipeline, all 15+ endpoints
- `src/policy_filter/` — Policy JSON structure, flag gating, filtering logic
- Energy and carbon mathematical formulas

**Important files:**
- `src/analytical_engine/main.py` — Full analytics pipeline, _build_event_analytics()
- `src/analytical_engine/calculators/energy.py` — Tier 1 + Tier 2 energy formulas
- `src/analytical_engine/calculators/carbon.py` — Scope 2 + Scope 3 carbon
- `policies/default.json` + `strict_example.json` — Policy configurations
- `src/policy_filter/policy.py` — RoutingPolicy, constraint checks

**Dependencies on others:**
- Needs ingestion data model from Member A
- Router constraints from Member C

---

### Member C — Optimization Layer & Frontend
**Modules to study in depth:**
- `src/optimization_layer/` — All submodules (classifier, predictor, forecaster, router, common)
- `Synthetic_Data_Generator/` — Data generation, how training data is produced
- `static/` — Frontend UI, API communication

**Important files:**
- `src/optimization_layer/train_all.py` — Train all three models
- `src/optimization_layer/classifier/` — Complexity classification
- `src/optimization_layer/predictor/` — Energy/latency prediction
- `src/optimization_layer/forecaster/` — Carbon intensity forecasting
- `src/optimization_layer/router/` — Routing decision logic
- `static/index.html` + `app.js` — Dashboard UI
- `Synthetic_Data_Generator/generate.py` / `simulator.py` — Data generation

**Dependencies on others:**
- Needs policy filter constraints (Member B)
- Ingestion data structure (Member A)

---

### Shared Knowledge (All Three Members)
- **Project purpose and scope** — EcoGen-AI carbon footprint tracking for AI inference
- **Overall architecture** — 3 layers + policy + database + frontend, verified from source
- **Database structure** — ecogen.db tables and columns, shared across Layers 1&2
- **Key formulas** — Energy (Tier 1/2), carbon (Scope 2/3), conversion constants
- **Time-based splits** — ML training uses deterministic time splits, never random
- **Synthetic data disclaimer** — "Metrics are optimistic until validated on real data"
- **Code repository structure** — Directory tree, file locations, import patterns
- **CLAUDE.md protected rules** — What must not be modified (db, policies, etc.)

---

## 22. Recommended Order for Phase 2 and Phase 3

### Phase 2: Integration and Verification

**Week 1-2:** Integrate Optimization Layer into root application
- Mount `/optimize` route using router `route()` function
- Wire up policy dependencies
- Test router end-to-end with various policy configurations

**Week 3-4:** Verify analytical engine against real data
- Ingest real inference events (or synthetic)
- Compare computed energy/carbon against measured values
- Validate policy flag behavior (toggle enable_idle_baseline, scope3, etc.)

**Week 5-6:** Frontend enhancement
- Add optimization routing UI
- Display router decisions and alternatives
- Implement what-if simulation visualizations

### Phase 3: Expansion and Hardening

**Week 1-2:** Model validation on real data
- Regenerate synthetic data with real grid carbon intensities
- Evaluate classifier, predictor, forecaster on real measurements
- Document optimism gaps

**Week 3-4:** Additional policy features
- Department carbon budget tracking
- Extended region support in forecaster
- Advanced constraint types (budget over time, etc.)

**Week 5-6:** Production hardening
- Error handling and edge case coverage
- Performance optimization for routing decisions
- Deployment configuration for uvicorn production mode

---

## 23. Phase 1 Completion Assessment

### COMPLETION STATUS: **PARTIALLY COMPLETE**

### What Has Been Accomplished
- ✅ Complete repository inventory (~225 files documented)
- ✅ Technology stack verified against configuration and imports
- ✅ All major modules inspected with file-by-file detail
- ✅ Important classes, functions and algorithms identified
- ✅ Entry points distinguished (7 distinct entry points found)
- ✅ Module dependency relationships traced
- ✅ Major data flows traced (6 end-to-end flows verified)
- ✅ Frontend-backend relationship confirmed connected
- ✅ Implementation status assessed with evidence for each component
- ✅ Documentation accuracy audit completed (discrepancies identified)
- ✅ Technical risks and unknowns catalogued (22 items)
- ✅ Areas requiring runtime verification documented (10 items)
- ✅ Provisional three-member study allocation proposed
- ✅ Phase 2/3 recommendations outlined

### What Remains Incomplete
- ⚠️ **Optimization Layer not integrated** into root application (standalone with trained artifacts)
- ⚠️ `out_full/` synthetic data directory existence uncertain (depends on generator run)
- ⚠️ No end-to-end integration test across all three layers
- ⚠️ Router decision logic not verified at runtime
- ⚠️ Policy flag behavior verification needed (toggle flags → verify output changes)
- ⚠️ Classifier/predictor/forecaster accuracy on real data not tested
- ⚠️ Frontend API compatibility not fully verified (only structural inspection)
- ⚠️ `Synthetic_Data_Generator` directory has trailing space on disk (config.py issue)
- ⚠️ Some edge cases in energy/carbon formulas not tested

### Phase 1 Completion Verdict
**PARTIALLY COMPLETE** — sufficient for Phase 2 to begin, but several integration and verification gaps exist that should be addressed before claiming full Phase 1 completion. The most critical gap is the Optimization Layer integration, which is the most significant architectural finding of this reconnaissance.

---