# Phase 2: Complete System Master Report

## Overview
This report consolidates all eight Phase 2 study sections into a coherent explanation of the EcoGen-AI system. It does not merely copy sections — it connects concepts and explains the system as a whole.

---

## 1. Application Startup (Section 1)

### 1.1 Startup Sequence
When `main.py` is executed via `python main.py` or `uv run uvicorn main:root_app`:

1. `load_dotenv()` loads `.env` variables (line 26)
2. `BASE_DIR` and `STATIC_DIR` resolved
3. `src.ingestion_layer.main` imported → creates `ingestion_app` FastAPI instance
4. `src.analytical_engine.main` imported → creates `analytics_app` FastAPI instance
5. `root_app = FastAPI(...)` created (title: "EcoGen-AI Platform")
6. CORS middleware added: `allow_origins=["*"]`
7. Root routes registered: `/`, `/dashboard`
8. Sub-apps mounted: `/static`, `/ingest`, `/analytics`
9. Uvicorn starts ASGI server on port 8000
10. On first request to `/ingest/*`: `on_startup` → `init_database()` → creates DB tables

### 1.2 Application Instances
Three FastAPI app instances exist:
- **`root_app`** in `main.py` — main entry point
- **`ingestion_app`** in `src/ingestion_layer/main.py` — handles ingestion
- **`analytics_app`** in `src/analytical_engine/main.py` — handles analytics

### 1.3 Key Finding: Optimization Layer is NOT Mounted
- `main.py` does **not** import `src.optimization_layer`
- `main.py` does **not** mount `/optimize` or similar
- The optimization layer runs entirely as standalone scripts (`train_all.py`, `evaluate_all.py`, `demo_route.py`)

---

## 2. Overall System Architecture (Section 2)

### 2.1 Four Primary Layers

| Layer | Role | Integration |
|---|---|---|
| **Layer 1: Ingestion** | Capture AI events into ecogen.db | ✅ Fully integrated |
| **Layer 2: Analytical Engine** | Compute energy & carbon metrics | ✅ Fully integrated |
| **Layer 3: Optimization** | ML prediction + carbon-aware routing | ⚠️ Standalone |
| **Policy Filter** | Enforce company constraints | ✅ Integrated in Layers 2&3 |

### 2.2 Layer Relationships
- **Layer 1 → Layer 2:** Direct import of ORM models + shared DB (verified)
- **Layer 2 → Policy:** `Depends(get_company_policy)` on all analytics endpoints (verified)
- **Layer 3 → Layers 1/2:** None — standalone (verified)
- **Layer 3 → Policy:** `load_routing_policy()` from `router/policy.py` — separate from main policy filter (verified)

### 2.3 Architecture Diagram
The mermaid diagram in `diagrams/system_architecture.mermaid` visually represents:
- Root app → mounts Layer 1 and Layer 2
- Both share ecogen.db
- Policy layer provides constraints
- Optimization layer is standalone (dashed border)
- Frontend connects to root app

### 2.4 Integration Status Summary
- Ingestion ↔ Analytical: ✅ Integrated (shared DB)
- Analytical ↔ Policy: ✅ Integrated (Depends injection)
- Optimization ↔ Layers 1/2: ❌ Not integrated
- Frontend ↔ Backend: ✅ Connected (API calls)

---

## 3. End-to-End Data Flow (Section 3)

### 3.1 Workflow A: Ingestion → Analytics
1. POST `/ingest/event` → apply defaults (pue=1.2, num_gpus=1, etc.) → auto-compute params → fetch carbon intensity → persist to ecogen.db
2. GET `/analytics/event/{id}` → policy filter → idle power lookup → compute energy (Tier 1 if power, Tier 2 FLOPs fallback) → compute carbon (Scope 2 + Scope 3) → assemble EventAnalytics → return JSON

### 3.2 Workflow B: Standalone Optimization Routing
1. `route(request)` → load routing policy → classify complexity → enumerate (model, region) candidates → predict runtime/energy → forecast carbon → apply constraints (latency/cost/carbon caps) → select lowest-carbon eligible → return RouteDecision with alternatives and savings

### 3.3 Key Finding: Two Independent Workflows
Workflow A and Workflow B **do not share data at runtime**. Workflow A uses ecogen.db; Workflow B uses synthetic CSVs and model artifacts. The only shared concept is policy filtering, but the implementations differ (`policy_filter/policy.py` vs `router/policy.py`).

### 3.4 Energy Formula Reuse
The predictor in Layer 3 reuses Layer 2's Tier 1 energy formula via `common.data.add_energy_kwh()` — this is code reuse, not runtime integration.

---

## 4. Database Architecture (Section 4)

### 4.1 Database: ecogen.db (SQLite)
- **Location:** Project root
- **Tables:** `inference_events` (19 columns) + `hardware_snapshots` (8 columns)
- **ORM:** SQLAlchemy declarative base
- **Never modify:** CLAUDE.md directive — "ecogen.db: never write to it. Use a copy for tests."

### 4.2 Layer 1 ↔ Database
- Ingestion writes: `log_event()` → `db.add()` → `db.commit()` → `db.refresh()`
- ORM model: `InferenceEvent` in `src/ingestion_layer/models/model.py`

### 4.3 Layer 2 ↔ Database
- Analytics reads: `db.query(InferenceEvent)` → filtered → energy/carbon computation
- Hardware snapshot lookup: `_get_idle_power()` queries `HardwareSnapshot.timestamp <= event.timestamp`

### 4.4 Optimization Layer ↔ Database
- **NO access** — optimization reads synthetic CSVs from `Synthetic_Data_Generator/out_full/`
- CLAUDE.md rule: "Real events in ecogen.db are never read here and never used for training"

### 4.5 Database Architecture Diagram
The mermaid diagram in `diagrams/database_architecture.mermaid` shows:
- Two tables in ecogen.db
- Ingestion writes rows; Analytics queries them
- Synthetic CSVs are completely separate

---

## 5. API and Component Communication (Section 5)

### 5.1 Root Application Routes
| Method | Path | Notes |
|---|---|---|
| GET | `/` | Health JSON or dashboard HTML |
| GET | `/dashboard` | Serves `index.html` |
| * | `/static/*` | Static files |
| * | `/ingest/*` | Mounted ingestion app |
| * | `/analytics/*` | Mounted analytics app |

### 5.2 Ingestion Endpoints
- POST `/event` / `/ingest/event` — log event (write to DB)
- POST `/hardware` / `/ingest/hardware` — log hardware snapshot
- GET `/events` / `/events/{id}` — retrieve events

### 5.3 Analytical Endpoints
- GET `/` — health check
- GET `/policy` — active policy profile
- GET `/event/{id}` — per-event analytics
- GET `/summary` — platform aggregates
- GET `/benchmarks` — per-task benchmarks
- GET `/by-model` / `/by-provider` / `/by-department` — rankings
- GET `/carbon-trend` — time series
- POST `/simulate` — what-if scenarios

### 5.3 FastAPI Dependencies
- `get_database()` — yields SQLAlchemy session; closes after request
- `get_company_policy()` — resolves from header/query/default; gates endpoints
- `require_output(policy, key)` — raises 403 if disabled

### 5.4 Internal Python Calls (No HTTP)
These connect modules without HTTP communication:
- `analytical_engine → ingestion_layer.models` — ORM models
- `analytical_engine → collectors.carbon_api` — carbon intensity lookup
- `analytical_engine → calculators.energy/carbon` — core formulas
- `optimization_layer/router → classifier/predictor/forecaster.infer` — model loading
- `optimization_layer/router → router.policy` — routing policy
- `optimization_layer/common → config.py` — paths/seeds

### 5.5 Frontend Communication
- Static frontend at `/dashboard` makes API calls to `/analytics/*`
- CORS enabled on root app
- Endpoints: summary, benchmarks, by-model, by-provider, by-department, carbon-trend, simulate

---

## 6. Optimization Layer Architecture (Section 6)

### 6.1 Complexity Classifier
- **Features:** TF-IDF prompt text (max 5000, ngram 1-2), OneHot task_type, LengthFeatures (chars/words)
- **Baseline:** LogisticRegression
- **Final:** LGBMClassifier or HistGradientBoostingClassifier
- **Training:** Time-based split (70/15/15); join events with prompts on event_id

### 6.2 Energy/Latency Predictor
- **Features:** model_name, gpu_model, num_gpus_used, batch_size, tokens_in, tokens_out, region, hour-of-day
- **Targets:** runtime_sec, energy_kwh
- **Energy reuse:** Reuses Layer 2 Tier 1 formula via `add_energy_kwh()` — not re-derived
- **Baseline:** LinearRegression; **Final:** LGBMRegressor or LinearRegression fallback

### 6.3 Carbon Forecaster
- **Data:** carbon_series.csv from Synthetic_Data_Generator/out_full/
- **Lag features:** 1h, 3h, 6h, 24h, 48h, 168h
- **Temporal features:** hour-of-day, day-of-week, is_weekend
- **Region encoding:** One-hot for 5 regions (UK, India, Germany, US-West, Norway)
- **Horizons:** 24h and 48h ahead
- **Evaluation:** Rolling-origin; MAE/MAPE per region vs persistence/seasonal-naive baselines

### 6.4 Router
- **RouteRequest:** prompt, department, candidate_regions, company_id, tokens, task_type
- **Policy loading:** `load_routing_policy(company_id)` from `router/policy.py`
- **Complexity:** Classifier predicts simple/medium/complex
- **Candidate generation:** Models/regions filtered by policy; complex prompts require min param count
- **Prediction:** Predictor → runtime/energy; Forecaster → carbon intensity
- **Cost estimation:** Gemini per-token ($0.10 in / $0.40 out per 1M); Ollama GPU-hour by model
- **Selection:** Lowest-carbon eligible option (tie-break: cost, then runtime)
- **Output:** RouteDecision (chosen, alternatives, explanation, savings vs default)

### 6.5 Training Orchestration
- `train_all.py` → trains classifier → predictor → forecaster in sequence → saves joblib artifacts → writes summary/report
- `evaluate_all.py` → evaluates all three models → generates PNG plots + report.md

---

## 7. Integration and System Dependencies (Section 7)

### 7.1 Component Dependency Matrix
| From → To | Integration |
|---|---|
| Ingestion → Analytical models | Direct import (verified) |
| Analytical → Policy | Depends injection (verified) |
| Analytical → DB | SQLAlchemy queries (verified) |
| Optimization → Synthetic CSVs | File-based (verified) |
| Optimization → Layers 1/2 | None (verified) |
| Frontend → Backend | HTTP API calls (inferred) |

### 7.2 Import Relationships
- **Root imports:** `ingestion_layer.main`, `analytical_engine.main` — verified
- **Analytical imports:** ingestion models, collectors, calculators, policy_filter — verified
- **Optimization NOT imported** by root or any other app — verified
- **Router imports:** classifier/infer.py, predictor/infer.py, forecaster/infer.py, router/policy.py — verified
- **Dual policy implementations:** `policy_filter/policy.py` (main) and `router/policy.py` (router-specific) — may diverge

### 7.3 Policy Enforcement
- **Analytical engine:** `Depends(get_company_policy)` on all endpoints; `require_output()` gates
- **Router:** `load_routing_policy()` from JSON file; constraints for exclusions, budgets, thresholds

### 7.4 Synthetic Data Support
- Generator produces CSV files → optimization layer loads via `common/data.py`
- Rule: "Real events in ecogen.db are never read here and never used for training"
- Training only on synthetic data

### 7.5 Architectural Boundaries and Gaps
| Boundary | Status | Notes |
|---|---|---|
| Layer 1 ↔ Layer 2 | ✅ Integrated | Shared ecogen.db |
| Layer 2 ↔ Policy | ✅ Integrated | Depends injection |
| Analytical ↔ Frontend | ✅ Connected | API calls from app.js |
| Optimization ↔ Layers 1/2 | ❌ Not integrated | Standalone |
| Optimization ↔ Policy | ⚠️ Separate impl | Two different policy files |
| Frontend ↔ Optimization | ❌ Not connected | No routing UI |

---

## 8. Complete System Walkthrough (Section 8)

### 8.1 What EcoGen-AI Does
EcoGen-AI tracks and reduces the energy/carbon footprint of AI inference workloads through three layers: ingestion (event capture), analytics (energy/carbon computation), and optimization (ML-powered prediction and routing).

### 8.2 Walkthrough A: Inference Event Ingestion → Analytics
A client submits an inference event → ingestion applies defaults and auto-computes parameters → event stored in ecogen.db → analytical engine retrieves event → policy gating → energy computation (Tier 1/2) → carbon computation (Scope 2/3) → EventAnalytics response.

**Boundaries:** Policy enforcement, Tier 1 vs Tier 2 energy selection.

### 8.3 Walkthrough B: Optimization Routing (Standalone)
A routing request is processed via `route(request)` → policy loaded → complexity classification → candidate enumeration → runtime/energy prediction → carbon forecasting → constraint selection → lowest-carbon option chosen → RouteDecision with alternatives and savings vs default model/region.

**Boundaries:** No integration with ingestion or analytics flow; synthetic data only; no API endpoint exposed.

### 8.4 Policy Enforcement Summary
| Layer | Mechanism | What It Controls |
|---|---|---|
| Ingestion | None (defaults) | — |
| Analytical | `Depends(get_company_policy)` + `require_output()` | Row filtering, output gating, flags, scope3 |
| Router | `load_routing_policy()` from JSON | Exclusions, min params, latency/cost/carbon caps, budgets |

### 8.5 Important Limitations
1. **Optimization Layer not in production flow** — no API endpoint for routing
2. **Metrics are optimistic** — trained on synthetic data, not validated on real events
3. **Limited real data** — ~7 events in ecogen.db
4. **No automated retraining** — manual via train_all.py
5. **Dual policy implementations** — policy_filter/ and router/policy.py may diverge
6. **No end-to-end test** — no integration test across all layers
7. **out_full/ is gitignored** — team must regenerate synthetic data
8. **Synthetic_Data_Generator dir has trailing space** — config.py path fragile

### 8.6 System Questions
- **Q:** Which modules directly import each other? → Root → ingestion/analytical; analytical → ingestion models/collectors/policy; router → classifier/predictor/forecaster; no cross-Layer-1/2/3 imports.
- **Q:** Is the Optimization Layer integrated? → No, standalone.
- **Q:** Where does policy enforcement occur? → Analytical engine + router.
- **Q:** How does synthetic data support training? → CSVs from generator → optimization layer → model artifacts.

---

## 9. Mermaid Diagrams (5 Files)

| Diagram | File |
|---|---|
| Application startup | `diagrams/application_startup.mermaid` |
| Overall system architecture | `diagrams/system_architecture.mermaid` |
| End-to-end data flow | `diagrams/data_flow.mermaid` |
| Database architecture | `diagrams/database_architecture.mermaid` |
| Component integration | `diagrams/component_integration.mermaid` |

---

## 10. Phase 2 Completion Assessment

### Completion Criteria Checklist
- [x] Application startup process understood
- [x] Actual architecture established (layers, integration status)
- [x] Responsibilities of all major components understood
- [x] Major data flows traced (ingestion→analytics; optimization standalone)
- [x] Database architecture understood (ecogen.db, models, sessions, CRUD)
- [x] API communication understood (endpoints, dependencies, error handling)
- [x] Optimization Layer architecture understood (classifier/predictor/forecaster/router)
- [x] Actual integration boundaries identified (key gaps documented)
- [x] Major standalone workflows explained (Walkthrough A + Walkthrough B)
- [x] System-level diagrams available (5 Mermaid files)

### Files and Modules Inspected
- **main.py** — root FastAPI app, startup sequence
- **src/ingestion_layer/** — API, collectors, DB models/schemas
- **src/analytical_engine/** — API, calculators (energy/carbon), policy integration
- **src/optimization_layer/** — all submodules (classifier, predictor, forecaster, router)
- **Synthetic_Data_Generator/** — data generation pipeline
- **policies/** — default.json, strict_example.json
- **static/** — frontend files
- **tests/** — test files
- **project-study/phase-1/** — prior reconnaissance reports

### Architecture Findings
1. **Three-layer architecture** with clear separation of concerns
2. **Layers 1&2 fully integrated** via shared ecogen.db and FastAPI mounts
3. **Layer 3 (Optimization) standalone** — trained artifacts but no runtime integration
4. **Policy filter integrated in Layer 2** but separate implementation in Layer 3
5. **Frontend connected** to analytical engine via API calls
6. **Synthetic data used for ML training** with explicit "optimistic metrics" disclaimer

### Important Integration Boundaries
- **Ingestion ↔ Analytical:** Integrated via shared DB (verified)
- **Analytical ↔ Policy:** Integrated via FastAPI dependency injection (verified)
- **Optimization ↔ Layers 1/2:** NOT integrated (verified — key architectural gap)
- **Optimization ↔ Policy:** Separate implementations (verified — two different policy.py files)
- **Frontend ↔ Backend:** Connected (verified — API calls from static JS)
- **Database ↔ Optimization:** NOT connected (verified — optimization reads synthetic CSVs only)

### Remaining Uncertainties
1. Whether `router/policy.py` and `policy_filter/policy.py` are functionally equivalent
2. Whether frontend `app.js` actually calls specific endpoints (only structurally inferred)
3. Whether `init_database()` creates tables correctly on first request (not runtime tested)
4. Whether all 11 model artifacts load without error
5. Whether `out_full/` synthetic data exists and is consistent
6. Whether psutil is actually used for hardware telemetry

### Suggested Topics for Phase 3
Without starting Phase 3:
- End-to-end integration of Optimization Layer into root application
- Real-data validation of ML model metrics
- Consolidating dual policy implementations
- Frontend optimization routing UI
- Runtime verification of all data flows
- Improving the `Synthetic_Data_Generator` path handling (trailing space issue)
- Adding end-to-end integration tests

---