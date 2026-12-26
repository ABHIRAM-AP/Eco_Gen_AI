# Architecture Analysis

## Overall Architecture
EcoGen-AI is a **modular layered API system** with two runtime-mounted layers and a standalone optimization module. The root FastAPI application (`main.py`) mounts only two sub-applications. The Optimization Layer (Layer 3) is NOT mounted as a FastAPI sub-application; it is a standalone Python package that can be called directly.

### Root Application Registration (Verified)
**File**: `main.py` (lines 99-101)
```python
root_app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
root_app.mount("/ingest", ingestion_app)
root_app.mount("/analytics", analytics_app)
```

**Registered URL prefixes:**
| Prefix | Mounted App | Source |
| :--- | :--- | :--- |
| `/static` | StaticFiles | `main.py` line 99 |
| `/ingest` | `src.ingestion_layer.main:app` | `main.py` line 100 |
| `/analytics` | `src.analytical_engine.main:app` | `main.py` line 101 |

**NOT registered:** `/optimize`, `/route`, or any Optimization Layer endpoint. The router function `route()` in `src/optimization_layer/router/route.py` is a standalone Python function, not a FastAPI endpoint.

### High-Level Diagram (Mermaid — Source-Verified Only)
```mermaid
graph TD
    %% Root
    A[Root FastAPI App<br/>main.py]:::root

    %% Layer 1
    subgraph L1[Ingestion Layer<br/>src/ingestion_layer/]
        direction TB
        I1[FastAPI App<br/>/event, /hardware]:::endpoint
        I2[SQLAlchemy ORM<br/>InferenceEvent, HardwareSnapshot]:::db
        I3[Collectors<br/>gen_ai_data, hardware_data, carbon_api]:::collector
        I4[Database Session]:::db
    end

    %% Layer 2
    subgraph L2[Analytical Engine<br/>src/analytical_engine/]
        direction TB
        A1[FastAPI App<br/>/analytics/*]:::endpoint
        A2[Energy Calculator<br/>calculators/energy.py]:::calc
        A3[Carbon Calculator<br/>calculators/carbon.py]:::calc
        A4[Benchmark Reports<br/>benchmarks.py]:::report
        A5[Policy Filtering<br/>build_filtered_event_query]:::policy
    end

    %% Policy Filter
    subgraph POL[Policy Filter<br/>src/policy_filter/]
        direction TB
        P1[Policy JSON<br/>policies/default.json, strict_example.json]:::config
        P2[Policy Loader<br/>load_policy, get_company_policy]:::config
        P3[Row/Output Filtering<br/>filter_events, require_output]:::policy
    end

    %% Optimization (Standalone)
    subgraph L3[Optimization Layer<br/>src/optimization_layer/]
        direction TB
        O1[Classifier<br/>classifier/infer.py, model.py]:::ml
        O2[Predictor<br/>predictor/infer.py, model.py]:::ml
        O3[Forecaster<br/>forecaster/infer.py, model.py]:::ml
        O4[Router<br/>router/route.py]:::router
        O5[Model Artifacts<br/>models/*.joblib, *.json]:::artifacts
        O6[Training Data<br/>Synthetic_Data_Generator/out_full/*.csv]:::data
    end

    %% Frontend
    subgraph FRT[Frontend<br/>static/]
        direction TB
        F1[index.html]:::frontend
        F2[app.js, charts.js]:::frontend
    end

    %% Database
    subgraph DB[ecogen.db]:::db
        direction TB
        DB1[InferenceEvent table]:::dbrow
        DB2[HardwareSnapshot table]:::dbrow
    end

    %% Connections
    A --> I1:::rootconn
    A --> A1:::rootconn
    A --> F1:::rootconn

    I1 --> I2:::rootconn
    I1 --> I3:::rootconn
    I2 --> I4:::rootconn
    I4 --> DB1:::rootconn
    I4 --> DB2:::rootconn

    DB1 --> A5:::rootconn
    DB1 --> A1:::rootconn

    A1 --> A2:::rootconn
    A1 --> A3:::rootconn
    A1 --> A4:::rootconn
    A1 --> P3:::rootconn

    P2 --> P3:::rootconn
    P3 --> A5:::rootconn
    P3 --> A1:::rootconn

    O4 --> O1:::rootconn
    O4 --> O2:::rootconn
    O4 --> O3:::rootconn
    O4 --> P2::<rfl:parameter name="rootconn
    O4 --> O5:::rootconn
    O4 --> O6::<rfl:parameter name="rootconn

    F1 --> F2:::rootconn
    F1 --> A1::<rfl:parameter name="rootconn
    F2 --> A1::<rfl:parameter name="rootconn

    classDef root fill:#f9f,stroke:#333,stroke-width:2px
    classDef endpoint fill:#bbf,stroke:#333
    classDef db fill:#fbb,stroke:#333
    classDef collector fill:#fbf,stroke:#333
    classDef calc fill:#bfb,stroke:#333
    classDef report fill:#bff,stroke:#333
    classDef policy fill:#ffb,stroke:#333
    classDef ml fill:#f99,stroke:#333
    classDef router fill:#9f9,stroke:#333
    classDef artifacts fill:#aaa,stroke:#333
    classDef data fill:#ddd,stroke:#333
    classDef frontend fill:#fff,stroke:#333
    classDef dbrow fill:#fdd,stroke:#333
    classDef rootconn stroke-width:2px
```

### Layer Responsibilities

#### Layer 1: Ingestion (`src/ingestion_layer/`)
- **Role**: Capture and persist AI inference events and hardware telemetry.
- **Entry points**: `main.py` FastAPI app with `/event` and `/hardware` endpoints.
- **Data stored**: `InferenceEvent` rows (~20 columns) and `HardwareSnapshot` rows (device power draw, GPU util, idle baseline).
- **Integration**: Directly writes to `ecogen.db`. On startup (`on_startup`), calls `init_database()` to ensure tables exist.
- **Collectors**: `gen_ai_data.py` (param counts), `hardware_data.py` (psutil telemetry), `carbon_api.py` (live carbon intensity).

#### Layer 2: Analytical Engine (`src/analytical_engine/`)
- **Role**: Compute energy (kWh) and carbon (gCO2eq) metrics from persisted events. Provide benchmarking, summaries, and what-if simulation.
- **Entry point**: `main.py` FastAPI app mounted at `/analytics`.
- **Key formulas** (repo-confirmed):
  - Energy Tier 1: `energy_kwh = power_draw_watts × pue × runtime_sec / 3.6e6`
  - Carbon Scope 2: `gCO2eq = energy_kwh × carbon_intensity_gco2_per_kwh`
  - Carbon Scope 3 (embodied): Uses GPU model, hardware install date.
- **Integration**: Reads from `ecogen.db` using policy-filtered queries (`build_filtered_event_query`). Applies `Policy.outputs` gates (403 if disabled). Calls `_build_event_analytics()` per event to produce `EventAnalytics` response objects.

#### Optimization Layer (Layer 3) (`src/optimization_layer/`)
- **Role**: ML-powered prediction and routing decisions. Given a prompt/config, select the lowest-carbon (model, region) option within quality constraints.
- **Submodules** (all standalone, no auto-injection):
  - **Classifier**: Predicts `simple | medium | complex` from prompt text + task_type.
  - **Predictor**: Predicts `runtime_sec` and `energy_kwh` from model/GPU/tokens/region.
  - **Forecaster**: Forecasts hourly carbon intensity per region (24h / 48h horizons).
  - **Router**: Core `route()` function in `router/route.py` — full decision pipeline.
- **Data sources**: Model artifacts (`models/*.joblib`), synthetic training data (`Synthetic_Data_Generator/out_full/`). Does NOT access `ecogen.db`.
- **Integration**: Stands alone. The router function can be called externally; there is no auto-hook into ingestion or analytical pipelines. A `/route` endpoint is documented as an "optional hook" behind a feature flag but is NOT implemented in `main.py`.

#### Policy Filter (`src/policy_filter/`)
- **Role**: Configure row-level inclusion/exclusion and output/calculation gating for all other layers.
- **Data source**: JSON profiles in `policies/` (`default.json`, `strict_example.json`).
- **Integration**: Imported by `src/analytical_engine/main.py` via `get_company_policy` dependency. Also used by optimization router (imports `load_routing_policy`).

### Module Dependencies (Evidence-Based)

| Imports From | Imported In | Purpose | Exact Import Path |
| :--- | :--- | :--- | :--- |
| `src.ingestion_layer.models.model` | `src.analytical_engine.main.py` line 27 | ORM models (`InferenceEvent`, `HardwareSnapshot`) | `from ..ingestion_layer.models.model import HardwareSnapshot, InferenceEvent` |
| `src.ingestion_layer.collectors.carbon_api` | `src.ingestion_layer.main.py` line 5 | Live carbon intensity lookup by region | `from .collectors.carbon_api import get_carbon_intensity` |
| `src.policy_filter.policy` | `src.analytical_engine.main.py` lines 51-58 | Policy loading, row filtering, output gating | `from ..policy_filter.policy import Policy, build_filtered_event_query, filter_events, get_company_policy, load_policy, require_output` |
| `src.optimization_layer.classifier.infer` | `src.optimization_layer.router.route.py` line 26 | Load trained classifier model | `from ..classifier.infer import load_final as load_classifier` |
| `src.optimization_layer.predictor.infer` | `src.optimization_layer.router.route.py` line 27 | Load trained runtime/energy predictor | `from ..predictor.infer import load_predictor` |
| `src.optimization_layer.forecaster.infer` | `src.optimization_layer.router.route.py` line 28 | Load trained carbon forecaster | `from ..forecaster.infer import load_forecaster` |
| `src.optimization_layer.common.data` | `src.optimization_layer.router.route.py` line 29 | Load carbon series, add energy_kwh | `from ..common.data import load_carbon_series` |
| `src.policy_filter.policy` | `src.optimization_layer.router.route.py` line 30 | Load company routing policy | `from .policy import RoutingPolicy, load_routing_policy` |

### Database Relationships
- **`ecogen.db`** is the central persistence store.
- **`InferenceEvent` table** (ingestion layer): ~20 columns including `id`, `model_name`, `task_type`, `tokens_in`, `tokens_out`, `runtime_sec`, `power_draw_watts`, `carbon_intensity`, `region`, `timestamp`, `provider`, `pue`, `gpu_model`, `num_gpus_used`, `batch_size`, `cost_usd`, `department`, `use_case`, `param_count_b`, `active_param_count_b`.
- **`HardwareSnapshot` table**: Device-level telemetry (power_draw_watts, gpu_util_pct, idle_power_baseline_w, timestamp, device_id, hardware_install_date).
- **Relationship**: `HardwareSnapshot` is looked up by timestamp to find the closest idle power baseline for energy calculations (`_get_idle_power` in `src/analytical_engine/main.py` lines 84-102).
- **Policy filtering**: Applied via `build_filtered_event_query()` which uses SQLAlchemy `load_only` for column projection and `or_`/`is_` for include/exclude logic (`src/policy_filter/policy.py` lines 196-229).
- **Optimization Layer does NOT access `ecogen.db`**: The router loads data from `Synthetic_Data_Generator/out_full/` CSV files via `common.data.load_carbon_series()`.

### End-to-End Data Flows (Verified)

#### Flow 1: Ingestion → Persistence → Analysis (VERIFIED)
1. Client POSTs to `/event` (ingestion layer).
2. Endpoint validates fields, applies defaults (pue=1.2, num_gpus_used=1, batch_size=1).
3. Model parameter counts estimated via `get_model_param_count()` if missing.
4. `InferenceEvent` ORM object created and committed to `ecogen.db`.
5. Client queries `/analytics/event/{id}`.
6. Analytical Engine fetches event, looks up latest `HardwareSnapshot` timestamp ≤ event timestamp.
7. Energy computed via `compute_energy()` using Tier 1 formula.
8. Carbon computed via `compute_carbon()` (Scope 2 + optional Scope 3).
9. `EventAnalytics` returned with energy/carbon breakdown.

#### Flow 2: Optimization Routing (STANDALONE)
1. Client calls `route(request)` from `src.optimization_layer.router`.
2. Policy loaded via `load_routing_policy(company_id)`.
3. Prompt classified via loaded classifier (`simple|medium|complex`).
4. Eligible (model, region) candidates enumerated respecting policy allow/deny lists.
5. For each candidate: predictor infers runtime + energy → forecaster forecasts carbon → gCO2e = energy × carbon_intensity; cost estimated.
6. Quality constraints checked (latency, cost, carbon caps, minimum model size for complex prompts).
7. Lowest-carbon eligible option selected; `RouteDecision` returned with explanation and savings vs default.

**Data sources**: `Synthetic_Data_Generator/out_full/carbon_series.csv`, `src/optimization_layer/models/*.joblib`. Does NOT query `ecogen.db`.

#### Flow 3: Frontend → Analytics (UNVERIFIED in Static Inspection)
1. Frontend (`static/index.html`) loads.
2. JavaScript calls `/analytics/summary`, `/analytics/benchmarks`, etc.
3. Backend returns computed reports.
4. Charts rendered in browser.

**Status**: Frontend-to-backend communication structurally plausible but not verified as live (no runtime execution performed per Phase 1 rules).

### Verified vs. Unverified Integrations

| Integration | Status | Evidence |
| :--- | :--- | :--- |
| Ingestion → DB → Analytical Engine | **STATICALLY VERIFIED** | `src/ingestion_layer/main.py` writes to DB; `src/analytical_engine/main.py` reads from DB with policy filtering. |
| Policy filtering across layers | **STATICALLY VERIFIED** | `src/policy_filter/policy.py` used by both `src/analytical_engine/main.py` and `src/optimization_layer/router/route.py`. |
| Optimization Layer submodules (train/eval/infer) | **STATICALLY VERIFIED (Standalone)** | `train_all.py`, `evaluate_all.py`, and individual `train.py`/`evaluate.py`/`infer.py` present; models saved to `models/`. |
| Optimization Layer → Production Hook | **NOT IMPLEMENTED** | Router function `route()` exists; no auto-injection into ingestion/analytical APIs documented. `/route` endpoint NOT found in `main.py`. |
| Frontend → Backend API | **UNVERIFIED** | Static files present; no runtime connection tested. |
| Real-event validation of ML metrics | **UNVERIFIED (Deliberately Optimistic)** | Documentation and code comments explicitly state metrics are "optimistic until validated on real data from `ecogen.db` (~7 events)." |

## Architecture Summary
EcoGen-AI separates concerns cleanly: ingestion persists, analysis computes, policies filter, and optimization predicts/routes. The Optimization Layer (Layer 3) is functionally complete but intentionally decoupled from the core pipelines; it operates as a standalone intelligence overlay using model artifacts and synthetic training data. The database (`ecogen.db`) is the single source of truth for event data, shared across the ingestion and analytical layers only.
