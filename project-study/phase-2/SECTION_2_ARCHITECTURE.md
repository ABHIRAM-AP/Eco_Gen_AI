# Phase 2, Section 2 — Overall System Architecture

## 1. Component Overview

### 1.1 Ingestion Layer (Layer 1)

**Purpose:** Capture and persist inference events with hardware telemetry and carbon data.

**Responsibilities:**
- Accept HTTP POST requests for inference events and hardware snapshots
- Apply default values (pue=1.2, num_gpus_used=1, batch_size=1)
- Auto-compute model parameters (param_count_b, active_param_count_b)
- Fetch live carbon intensity by region
- Persist events to ecogen.db
- Provide retrieval endpoints for events and hardware snapshots

**Inputs:** EventCreate schema (JSON), HardwareSnapshotCreate schema
**Outputs:** EventOut, HardwareSnapshotOut (JSON with DB-generated ID and timestamp)

**Important Dependencies:**
- `src.ingestion_layer.models.model` — InferenceEvent, HardwareSnapshot ORM
- `src.ingestion_layer.collectors` — carbon_api, gen_ai_data, hardware_data
- `src.ingestion_layer.database.db` — init_database, get_database

**Communicates with:**
- ecogen.db (SQLite) via SQLAlchemy
- External carbon intensity API (via carbon_api collector)

**Integration status:** ✅ Fully integrated — mounted at `/ingest`

---

### 1.2 Analytical Engine (Layer 2)

**Purpose:** Convert raw ingestion data into energy (kWh) and carbon (gCO2eq) metrics.

**Responsibilities:**
- Compute energy using Tier 1 (measured power) or Tier 2 (FLOPs estimation fallback)
- Compute carbon using Scope 2 (operational) + Scope 3 (embodied amortized)
- Provide per-event, summary, benchmark, ranking, comparison, trend, and simulation endpoints
- Gate outputs based on company policy

**Inputs:** InferenceEvent IDs, date ranges, policy profile
**Outputs:** EventAnalytics, SummaryReport, BenchmarkReport, ModelRanking, ProviderComparison, DepartmentAttribution, CarbonTrendPoint, SimulationResult

**Important Dependencies:**
- `src.ingestion_layer.models.model` — InferenceEvent, HardwareSnapshot
- `src.ingestion_layer.collectors.carbon_api` — get_carbon_intensity
- `src.analytical_engine.calculators.energy` — compute_energy
- `src.analytical_engine.calculators.carbon` — compute_carbon
- `src.analytical_engine.calculators.benchmarks` — benchmarks, rankings, comparisons
- `src.policy_filter.policy` — Policy, get_company_policy, filter_events, require_output

**Communicates with:**
- ecogen.db (read-only)
- Policy filter (per-request policy loading)

**Integration status:** ✅ Fully integrated — mounted at `/analytics`

---

### 1.3 Policy Filter

**Purpose:** Company policy constraints that gate and filter output.

**Responsibilities:**
- Load JSON policy profiles from `policies/`
- Apply row filters (include/exclude departments, models, providers, regions, task types)
- Gate output fields (enable/disable analytics endpoints)
- Apply field masking (hide sensitive fields like use_case, cost_usd)
- Enforce flags (enable_idle_baseline, enable_token_efficiency, enable_cost_tracking)
- Provide department carbon budgets

**Inputs:** Policy name, InferenceEvent rows, Policy context
**Outputs:** Filtered event lists, gated analytics responses, masked fields

**Important Dependencies:**
- `src.ingestion_layer.models.model` — InferenceEvent (for filtering)
- `policies/*.json` — Policy profile files

**Communicates with:**
- Analytical Engine (via `get_company_policy` FastAPI dependency)
- Router (via `load_routing_policy()` in optimization layer)

**Integration status:** ✅ Integrated in analytical engine; ⚠️ Router uses a separate `router/policy.py` implementation

---

### 1.4 Optimization Layer (Layer 3)

**Purpose:** ML-powered complexity classification, energy/latency prediction, carbon forecasting, and carbon-aware routing.

**Responsibilities:**
- Classify prompt complexity (simple, medium, complex)
- Predict runtime_sec and energy_kwh per (model, region, tokens)
- Forecast carbon intensity per region per horizon (24h, 48h)
- Route requests to lowest-carbon eligible option within policy constraints

**Inputs:** RouteRequest (prompt, tokens, candidate regions, company_id), synthetic training data
**Outputs:** RouteDecision (chosen option, alternatives, explanation, savings), trained model artifacts

**Important Dependencies:**
- `src/optimization_layer/common/data` — load_events, load_prompts, load_carbon_series
- `src/optimization_layer/common/splits` — split_events_by_time, assert_no_leakage
- `src/optimization_layer/config` — PROJECT_ROOT, SEED, MODELS_DIR, HAS_LIGHTGBM
- `Synthetic_Data_Generator/out_full/` — events.csv, prompts.csv, carbon_series.csv
- `policies/*.json` — routing constraints

**Communicates with:**
- Synthetic data generator (training data)
- Policy files (routing constraints)
- Trained model artifacts (joblib files)

**Integration status:** ⚠️ Standalone — not mounted in root app, not imported by main.py

---

### 1.5 Synthetic Data Generator

**Purpose:** Offline generator for Layer 3 training data.

**Responsibilities:**
- Generate synthetic inference events with realistic parametric relationships
- Generate prompt text with complexity labels
- Generate carbon intensity series per region
- Produce events.csv, prompts.csv, carbon_series.csv

**Inputs:** Configuration parameters (number of events, days, seed)
**Outputs:** CSV files in `out/` (smoke tests) and `out_full/` (full runs)

**Important Dependencies:**
- `Synthetic_Data_Generator/config.py` — paths, parameters
- `Synthetic_Data_Generator/simulator.py` — physics-style generation
- `Synthetic_Data_Generator/traffic.py` — traffic patterns
- `Synthetic_Data_Generator/carbon.py` — carbon profiles

**Communicates with:**
- Optimization Layer (training data consumer)

**Integration status:** ✅ Generates data consumed by Layer 3 training pipeline

---

### 1.6 Database (ecogen.db)

**Purpose:** Shared SQLite database for inference events and hardware snapshots.

**Responsibilities:**
- Store InferenceEvent rows (model, tokens, runtime, power, carbon, region, etc.)
- Store HardwareSnapshot rows (power draw, GPU utilization, idle baseline)
- Provide query interface for analytical engine

**Tables:**
- `inference_events` — 19 columns (id, model_name, task_type, tokens_in, tokens_out, runtime_sec, power_draw_watts, carbon_intensity, region, provider, pue, gpu_model, num_gpus_used, batch_size, cost_usd, department, use_case, param_count_b, active_param_count_b, timestamp)
- `hardware_snapshots` — 8 columns (id, device_id, power_draw_watts, gpu_util_pct, temp_c, idle_power_baseline_w, hardware_install_date, timestamp)

**Integration status:** ✅ Shared by Layers 1 and 2

---

### 1.7 Frontend (static/)

**Purpose:** Executive dashboard for viewing analytics and metrics.

**Responsibilities:**
- Serve HTML/CSS/JS dashboard at `/dashboard`
- Make API calls to `/analytics/*` endpoints
- Render charts and metrics visualizations

**Inputs:** User browser, API responses
**Outputs:** Rendered dashboard UI

**Important Dependencies:**
- `static/index.html`, `static/css/style.css`, `static/js/app.js`, `static/js/charts.js`

**Communicates with:**
- Root app (serves static files, provides dashboard endpoint)
- Analytical Engine (via API calls from app.js)

**Integration status:** ✅ Connected — serves dashboard, makes API calls

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph "Root ASGI Server (uvicorn, port 8000)"
        root["root_app: FastAPI (main.py)"]:::root
    end

    subgraph "Layer 1: Ingestion API (/ingest)"
        ingest["ingestion_app: FastAPI"]:::layer
        ingest_endpoints["/event, /hardware, /events, /hardware"]:::endpoints
    end

    subgraph "Layer 2: Analytical Engine (/analytics)"
        analytics["analytics_app: FastAPI"]:::layer
        analytics_endpoints["/summary, /benchmarks, /by-model, /simulate, ..."]:::endpoints
    end

    subgraph "Static Frontend"
        frontend["index.html + app.js + charts.js"]:::frontend
    end

    subgraph "Database (ecogen.db, SQLite)"
        db[("inference_events + hardware_snapshots")]:::db
    end

    subgraph "Policy Layer"
        policies["policies/*.json (default, strict_example)"]:::policy
    end

    subgraph "Layer 3: Optimization (Standalone)"
        opt["classifier + predictor + forecaster + router"]:::opt
        models["*.joblib + *_metadata.json"]:::artifacts
    end

    subgraph "Synthetic Data Generator"
        synth["generate.py / simulator.py / traffic.py"]:::synth
        synth_out["out/ + out_full/ (CSVs)"]:::synth
    end

    root -->|mount /ingest| ingest
    root -->|mount /analytics| analytics
    root -->|/dashboard| frontend
    root -->|/static| frontend

    ingest -->|CRUD| db
    analytics -->|queries| db
    analytics -->|policy gating| policies

    frontend -->|HTTP API calls| root

    opt -->|reads| synth_out
    opt -->|reads| policies
    opt -->|loads| models
    synth -->|generates| synth_out

    classDef root fill:#f9f,stroke:#333,stroke-width:2px
    classDef layer fill:#bfb,stroke:#333
    classDef endpoints fill:#bff,stroke:#333
    classDef frontend fill:#ffb,stroke:#333
    classDef db fill:#ddd,stroke:#333
    classDef policy fill:#fbf,stroke:#333
    classDef opt fill:#ccc,stroke:#333,stroke-dasharray:5 5
    classDef artifacts fill:#ccc,stroke:#333,stroke-dasharray:5 5
    classDef synth fill:#fbf,stroke:#333
```

---

## 3. Relationship Between Four Primary Layers

### Layer 1 (Ingestion) → Layer 2 (Analytical)
- **Integration type:** Direct Python import
- **Mechanism:** Analytical engine imports `InferenceEvent` and `HardwareSnapshot` from `src.ingestion_layer.models.model`
- **Data exchange:** Shared ecogen.db database (Layer 1 writes, Layer 2 reads)
- **Verified:** ✅ Source code shows direct import + shared DB

### Layer 2 (Analytical) → Policy Filter
- **Integration type:** FastAPI dependency injection
- **Mechanism:** `get_company_policy` dependency loaded per request
- **Data exchange:** Policy object gates outputs, filters rows, masks fields
- **Verified:** ✅ Source code shows `Depends(get_company_policy)` in all analytics endpoints

### Layer 3 (Optimization) → Policy Filter
- **Integration type:** File-based policy loading
- **Mechanism:** `load_routing_policy()` reads `policies/*.json`
- **Data exchange:** Policy constraints for routing (excluded models/regions, budgets, thresholds)
- **Verified:** ✅ Source code shows `load_routing_policy()` in `router/route.py`

### Layer 3 (Optimization) → Layers 1/2
- **Integration type:** NONE (standalone)
- **Mechanism:** No imports, no API calls, no shared database
- **Data exchange:** None at runtime
- **Verified:** ✅ `main.py` does not import optimization layer; `router/route.py` does not import from ingestion/analytical layers
- **Exception:** Predictor reuses Layer 2 energy formula via `common.data.add_energy_kwh()` — but this is a code reuse, not runtime integration

---

## 4. Component Dependency Summary

| Component | Depends On | Depended On By | Integration Type |
|---|---|---|---|
| Ingestion Layer | ecogen.db, collectors | Analytical Engine | Direct import + shared DB |
| Analytical Engine | Ingestion models, Policy Filter | Frontend | Direct import + FastAPI mounts |
| Policy Filter | policies/*.json, InferenceEvent | Analytical Engine, Router | Dependency injection / file load |
| Optimization Layer | Synthetic CSVs, policies/*.json, model artifacts | None (standalone) | None |
| Synthetic Data Generator | None (standalone) | Optimization Layer (training) | File-based data exchange |
| Database | None | Ingestion (writes), Analytical (reads) | Shared SQLite file |
| Frontend | Root app (static serving) | None | HTTP API calls |

---

## 5. Simple Explanation

EcoGen-AI is like a three-story building:
- **Ground floor (Layer 1):** The "reception desk" that takes in AI inference events and records them in a logbook (database).
- **Second floor (Layer 2):** The "accounting office" that reads the logbook and calculates energy use and carbon emissions.
- **Third floor (Layer 3):** The "consulting firm" that has its own ML models for predicting and routing, but operates independently — it doesn't talk to the other floors yet.

The policy filter is like a "rulebook" that both the accounting office and consulting firm follow, but they read it separately.

The frontend is the "display window" that shows the accounting office's results to visitors.

---

## 6. Verification Notes

- **STATICALLY VERIFIED**: All component relationships traced through source code inspection.
- **UNVERIFIED**: Whether components actually run and communicate at runtime (no application was started).
- **UNVERIFIED**: Whether the frontend actually renders and makes API calls successfully (only static code inspection).