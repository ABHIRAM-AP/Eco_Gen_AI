# Implementation Status

## Component Status with Evidence

### Ingestion Layer (`src/ingestion_layer/`)
- **Status**: **Implemented and Integrated**.
- **Evidence**:
  - FastAPI application `main.py` (lines 18-95) with functional endpoints:
    - `POST /event` and `POST /ingest/event` — log inference events, apply defaults (pue=1.2, num_gpus_used=1, batch_size=1), estimate param counts via `get_model_param_count()`, store `InferenceEvent` via SQLAlchemy ORM.
    - `POST /hardware` and `POST /ingest/hardware/auto` — log hardware snapshots, collect GPU power draw via `get_gpu_power_draw()`, CPU estimate via `get_cpu_power_estimate()`, idle baseline via `get_idle_power_baseline()`.
    - `GET /events` and `GET /events/{event_id}` — query `InferenceEvent` rows ordered by timestamp.desc().
    - `GET /hardware` and `GET /hardware/{snapshot_id}` — query `HardwareSnapshot` rows.
  - Database initialization on startup: `on_startup()` calls `init_database()` (line 23).
  - Dependency: `get_database` provides SQLAlchemy session.
- **Integration**: Directly writes to `ecogen.db`. The ingestion API is the primary entry point for event data; other layers query this DB.

### Analytical Engine (`src/analytical_engine/`)
- **Status**: **Implemented and Integrated**.
- **Evidence**:
  - FastAPI app `main.py` (full file, ~420 lines) with `/analytics/*` endpoints.
  - Energy computation: `compute_energy()` in `calculators/energy.py` implements repo-verified formula:
    `energy_kwh = power_draw_watts × pue × runtime_sec / 3.6e6` (Tier 1 measured).
    - Computation tier determined by `computation_tier == "tier1_measured"` when `power_draw_watts` is available, else `tier2_flops_fallback`.
  - Carbon computation: `compute_carbon()` in `calculators/carbon.py` implements:
    - Scope 2: `total_gco2eq = energy_kwh × carbon_intensity_gco2_per_kwh`.
    - Scope 3 (embodied): Uses `gpu_model`, `hardware_install_date` for amortized embodied carbon.
  - Endpoints verified:
    - `GET /` — health check with capabilities list.
    - `GET /event/{event_id}` — per-event analytics.
    - `GET /summary` — platform-wide aggregate report.
    - `GET /benchmarks` — per-task-type statistical profiles.
    - `GET /by-model`, `/by-provider`, `/by-department` — benchmark rankings.
    - `GET /carbon-trend` — time-series carbon intensity.
    - `POST /simulate` — what-if scenario (model/GPU/region swaps).
  - Policy integration: `get_company_policy` dependency; `require_output()` gates 403 if key disabled.
  - `_build_event_analytics()` assembles per-event energy, carbon, and efficiency metrics.

### Optimization Layer (`src/optimization_layer/`)
- **Overall Status**: **Implemented (Standalone)**. All submodules have training, evaluation, and inference code; however, no production integration with ingestion/analytical pipelines.

#### Submodule: Classifier (`src/optimization_layer/classifier/`)
- **Status**: **Implemented (Standalone)**.
- **Evidence**:
  - `model.py`: `BaselineClassifier` (TF-IDF + LogisticRegression) and `FinalClassifier` (same pipeline with LightGBM/HistGradientBoosting). `build_pipeline()` combines TfidfVectorizer, OneHotEncoder for task_type, and LengthFeatures (prompt chars/words).
  - `train.py`: Trains baseline and final models on synthetic data; saves `classifier_baseline.joblib`, `classifier_final.joblib`.
  - `evaluate.py`: Reports accuracy and macro-F1, confusion matrix.
  - `infer.py`: `load_final()` loads best persisted model; `classify()` single-prompt prediction.
  - `test_classifier.py`: Test file (not executed per Phase 1 rules).
  - Model artifacts: `src/optimization_layer/models/classifier_baseline.joblib`, `classifier_final.joblib`, `classifier_metadata.json`.
- **Training data**: `prompts.csv` joined with events (inner join on `event_id`). Labels: `simple`, `medium`, `complex`.

#### Submodule: Predictor (`src/optimization_layer/predictor/`)
- **Status**: **Implemented (Standalone)**.
- **Evidence**:
  - `model.py`: `LatencyEnergyPredictor` — one pipeline per target (`runtime_sec`, `energy_kwh`).
    - Features: `model_name`, `gpu_model`, `num_gpus_used`, `batch_size`, `tokens_in`, `tokens_out`, `region`, `timestamp` (hour-of-day).
    - Energy target computed via `add_energy_kwh()` from `common.data` (Layer 2 Tier 1 formula, not re-derived).
    - Fallback: `LinearRegression` if LightGBM not available.
  - `train.py`: `train_predictor()` — loads events, splits by time (`common.splits.split_events_by_time`), trains predictor, saves `predictor_runtime_sec.joblib`, `predictor_energy_kwh.joblib`, `predictor_metadata.json`.
  - `evaluate.py`: MAE, MAPE, R² per target.
  - `infer.py`: `load_predictor()`, `predict_runtime(X)`, `predict_energy(X)`.
  - `test_predictor.py`: Test file (not executed).
- **Energy formula reuse**: Explicit comment in `predictor/model.py` line 8: "Energy uses the Layer 2 Tier 1 formula (reused via common.data.add_energy_kwh), not a re-derived formula."

#### Submodule: Forecaster (`src/optimization_layer/forecaster/`)
- **Status**: **Implemented (Standalone)**.
- **Evidence**:
  - `model.py`: `CarbonForecaster` — LightGBM regressor with lag features, hour-of-day, day-of-week, region one-hot.
  - `train.py`: Trains per-region models with rolling-origin evaluation.
  - `evaluate.py`: MAE and MAPE per region vs baselines (persistence, seasonal-naive). Honest reporting if model does not beat seasonal-naive.
  - `infer.py`: `load_forecaster()`, `forecast(carbon, horizon, as_of)` — 24h / 48h horizons.
  - `test_forecaster.py`: Test file (not executed).
  - Model artifacts: `forecaster_24h.joblib`, `forecaster_48h.joblib`, `forecaster_metadata.json`.

#### Submodule: Router (`src/optimization_layer/router/`)
- **Status**: **Implemented (Standalone)**.
- **Evidence**:
  - `route.py`: Core function `route(request: RouteRequest) -> RouteDecision`.
    - Full pipeline: load policy → classify complexity → enumerate (model,region) candidates → predict runtime+energy → forecast carbon → compute gCO2e and cost → apply quality constraints (latency, cost, carbon caps, min model size for complex) → select lowest-carbon eligible → return `RouteDecision` with chosen, alternatives, explanation, savings vs default.
  - Static model metadata: `MODEL_PARAMS_B`, `MODEL_ACTIVE_PARAMS_B` dicts (gemini-2.0-flash 30B, llama3.1:8b 8B, etc.).
  - `_estimate_cost()`: Per-model pricing (gemini per-token rates; ollama GPU-hour rates).
  - `RouteRequest`, `Option`, `RouteDecision` dataclasses with `to_dict()` serialization.
  - No auto-injection into ingestion or analytical pipelines.

### Policy Filter (`src/policy_filter/`)
- **Status**: **Implemented and Integrated**.
- **Evidence**:
  - `policy.py`: `Policy` pydantic model loaded from JSON (`policies/default.json`, `policies/strict_example.json`).
  - `load_policy(name)`: Loads policy; returns default if name="default" and file missing.
  - `get_company_policy()`: FastAPI dependency resolving policy via `X-Company-ID` header → `?company_id` → `?profile` → `"default"`.
  - `require_output(policy, key)`: Raises `HTTP 403` if `policy.outputs.key` is `False`.
  - `build_filtered_event_query(db, policy, start, end)`: SQLAlchemy query with `load_only` column projection and include/exclude row filters.
  - `filter_events(events, policy)`: In-memory filtering after DB retrieval; applies row filters, `allow_tier2` check, field masking, overrides (pue/carbon_intensity).
  - Used by `src/analytical_engine/main.py` (import + dependency) and `src/optimization_layer/router/route.py` (import of `load_routing_policy`).

### Synthetic Data Generator (`Synthetic_Data_Generator/`)
- **Status**: **Implemented (Standalone)**.
- **Evidence**:
  - `generate.py`: Main generator; CLI interface `--events N --days D --seed S --output-dir DIR`. Produces `events.csv` and `prompts.csv` in specified output dir.
  - `traffic.py`: Generates time-distributed event stream simulating real usage.
  - `simulator.py`: Physics-style simulator with known parametric relationships (runtime ∝ tokens_out / GPU speed; carbon = base × daily_cycle × noise). This is the source of "optimistic" synthetic data.
  - `carbon.py`: Carbon intensity profiles per region with daily/weekly cycles.
  - `validate.py`: Validation logic for generated data.
  - `tests/test_synthetic.py`: Test suite (not executed).
  - Output directories `out/` (smoke) and `out_full/` (50k events, 90 days) are gitignored.
  - Synthetic rows have `use_case` prefixed `"syn_"`.

### Frontend (`static/`)
- **Status**: **Implemented (Standalone)**.
- **Evidence**:
  - `index.html`: Main dashboard structure.
  - `css/style.css`: Styling.
  - `js/app.js`: Frontend app logic; likely calls `/analytics/*` endpoints.
  - `js/charts.js`: Chart rendering (probably Chart.js).
- **Integration**: Structurally designed to communicate with backend `/analytics/*` endpoints; no runtime connection verified per Phase 1 rules.

### Tests (`tests/`)
- **Status**: **Partially Verified**.
- **Evidence**:
  - `test.py`: Core verification script (not executed).
  - `verify_all.py`: Comprehensive check script (not executed).
  - `Synthetic_Data_Generator/tests/test_synthetic.py`: Generator validation tests (not executed).

## Integration Summary

| Component | Implemented | Integrated into Main Pipelines | Status |
| :--- | :--- | :--- | :--- |
| Ingestion API → DB | Yes | Yes (core data flow) | Fully integrated |
| Analytical Engine → DB | Yes | Yes (policy-filtered queries) | Fully integrated |
| Policy Filter → All Layers | Yes | Yes (imported, used for gating) | Fully integrated |
| Optimization Classifier | Yes | No (standalone) | Functional but separate |
| Optimization Predictor | Yes | No (standalone) | Functional but separate |
| Optimization Forecaster | Yes | No (standalone) | Functional but separate |
| Optimization Router | Yes | No (standalone hook) | Functional demo, not production |
| Synthetic Data Generator | Yes | No (offline training data) | Standalone training source |
| Frontend | Yes | No (static, no confirmed live conn) | Dashboard UI only |

## Runtime Testing Requirements
- Phase 4 execution required to validate:
  - End-to-end flow from event ingestion → analytical metrics → optimization routing.
  - Model prediction accuracy on real hardware data (vs synthetic "optimistic" metrics).
  - Frontend → backend API communication (live dashboard).
  - Policy enforcement under varied configurations (strict_example.json vs default.json).

## Key Implementation Findings
1. **Energy formula is repo-fixed**: `energy_kwh = power_draw_watts × pue × runtime_sec / 3.6e6` appears in `src/analytical_engine/calculators/energy.py` and is reused (not re-derived) in `src/optimization_layer/predictor/model.py`.
2. **Time-based splits enforced**: All ML training uses `common.splits.split_events_by_time()` — never random splits, per CLAUDE.md rule.
3. **Policy is the integration glue**: `src/policy_filter/policy.py` is the single module imported by both analytical engine and optimization router, making it the de facto integration point.
4. **Optimization Layer is deliberately standalone**: The router function `route()` can be called independently; there is no auto-hook into ingestion or analytical pipelines. A `/route` endpoint is documented as "optional hook, feature flag default OFF."
5. **Synthetic data disclaimer is code-level**: Comments in `src/optimization_layer/README.md` and `Synthetic_Data_Generator/README.md` explicitly state metrics are "optimistic until validated on real data."
