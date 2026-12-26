# Phase 2, Section 5 — API and Component Communication

## 1. Root Application Routes (`main.py`)

| Method | Path | Handler | Description |
| :--- | :--- | :--- | :--- |
| GET | `/` | `root_endpoint` | Returns dashboard (HTML) or health JSON |
| GET | `/dashboard` | `get_dashboard` | Serves `static/index.html` |
| * | `/static/*` | StaticFiles | Serves static assets |
| * | `/ingest/*` | Mounted ingestion app | All ingestion endpoints |
| * | `/analytics/*` | Mounted analytics app | All analytics endpoints |

### Root App Details
- **Application:** `root_app = FastAPI(...)` — `main.py:35`
- **CORS:** `allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"]` (lines 49-55)
- **Health check:** `root_health()` returns platform status, mounted layers info

---

## 2. Ingestion Endpoints (`src/ingestion_layer/main.py`)

| Method | Path | Handler | DB | Policy |
| :--- | :--- | :--- | :--- | :--- |
| POST | `/event` | `log_event` | Write | No |
| POST | `/ingest/event` | `log_event` | Write | No |
| POST | `/hardware` | `log_hardware` | Write | No |
| POST | `/ingest/hardware` | `log_hardware` | Write | No |
| POST | `/hardware/auto` | `log_hardware_auto` | Write | No |
| POST | `/ingest/hardware/auto` | `log_hardware_auto` | Write | No |
| GET | `/events` | `get_events` | Read | No |
| GET | `/events/{event_id}` | `get_event` | Read | No |
| GET | `/hardware` | `get_hardware` | Read | No |
| GET | `/hardware/{snapshot_id}` | `get_hardware_snapshot` | Read | No |

### `/event` Endpoint Details
- **What it does:** Accepts inference event JSON, persists to `ecogen.db`, returns `EventOut`.
- **Input:** `EventCreate` schema (Pydantic).
- **Processing:** `log_event()` applies defaults (pue=1.2, num_gpus_used=1, batch_size=1), auto-computes param counts, fetches carbon intensity, creates ORM object, commits.
- **Database involved:** Yes (write).
- **Response:** `EventOut` with generated ID and timestamp.

---

## 3. Analytical Endpoints (`src/analytical_engine/main.py`)

| Method | Path | Handler | DB | Policy |
| :--- | :--- | :--- | :--- | :--- |
| GET | `/` | `health_check` | No | No |
| GET | `/policy` | `get_active_policy` | No | Yes |
| GET | `/event/{event_id}` | `get_event_analytics` | Read | Yes |
| GET | `/summary` | `get_summary` | Read | Yes |
| GET | `/benchmarks` | `get_benchmarks` | Read | Yes |
| GET | `/by-model` | `get_model_rankings` | Read | Yes |
| GET | `/by-provider` | `get_provider_comparison` | Read | Yes |
| GET | `/by-department` | `get_department_attribution` | Read | Yes |
| GET | `/carbon-trend` | `get_carbon_trend` | Read | Yes |
| POST | `/simulate` | `simulate` | Read | Yes |

### Key Endpoints

**`/event/{event_id}`** — `get_event_analytics`
- **What it does:** Full energy/carbon breakdown for a single event.
- **Input:** Event ID (path parameter).
- **Processing:** Fetches event, applies `filter_events()`, computes energy via `compute_energy()`, carbon via `compute_carbon()`, assembles `EventAnalytics`.
- **Database involved:** Yes (read).
- **Response:** `EventAnalytics` JSON.

**`/summary`** — `get_summary`
- **What it does:** Platform-wide aggregate snapshot of energy and carbon consumption.
- **Input:** Optional `start` and `end` date range query parameters.
- **Processing:** Loads filtered events, builds analytics for each, computes totals and averages.
- **Database involved:** Yes (read).
- **Response:** `SummaryReport` JSON.

**`/simulate`** — `simulate`
- **What it does:** What-if simulation comparing original vs alternative scenario.
- **Input:** `SimulationRequest` with `base_event_id`, optional `alt_*` overrides.
- **Processing:** Computes original analytics, applies overrides, computes simulated analytics, returns deltas and reductions.
- **Database involved:** Yes (read base event).
- **Response:** `SimulationResult` JSON.

---

## 4. Request Models

### `EventCreate` — `src/ingestion_layer/schemas/schema.py:5`
| Field | Type | Required | Default | Description |
|---|---|---|---|---|
| model_name | str | Yes | | AI model name |
| task_type | str | Yes | | Task type |
| tokens_in | int | No | 0 | Input tokens |
| tokens_out | int | No | 0 | Output tokens |
| runtime_sec | float | Yes | | Inference duration |
| power_draw_watts | float | No | None | Measured power |
| carbon_intensity | float | No | None | gCO2eq/kWh |
| region | str | No | None | Geographic region |
| provider | str | No | None | Model provider |
| pue | float | No | 1.2 | Power Usage Effectiveness |
| gpu_model | str | No | None | GPU model |
| num_gpus_used | int | No | 1 | Number of GPUs |
| batch_size | int | No | 1 | Batch size |
| cost_usd | float | No | None | Cost USD |
| department | str | No | None | Department |
| use_case | str | No | None | Use case |
| param_count_b | float | No | None | Model params (billions) |
| active_param_count_b | float | No | None | Active params (billions) |

---

## 5. FastAPI Dependencies

### Database Dependency
- **`get_database()`** — yields SQLAlchemy session; closes after request.
- **Ingestion:** `src/ingestion_layer/database/db.py` — `SessionLocal` bound to engine.
- **Analytical:** `src/analytical_engine/database/db.py` — `_SessionLocal` bound to engine.
- **Both point to same `ecogen.db` file.**

### Policy Dependency
- **`get_company_policy()`** — resolves policy from `X-Company-ID` header, `?company_id`, or `?profile` query param; defaults to `"default"`.
- **Used by:** All analytical engine endpoints except health check.

### Policy Gating
- **`require_output(policy, key)`** — raises HTTP 403 if the output key is disabled in policy (e.g., `"summary"`, `"benchmarks"`, `"by_model"`, etc.).

---

## 6. Error Handling

| Status | Trigger | Location |
| :--- | :--- | :--- |
| 404 | Missing event or hardware snapshot | `get_event`, `get_hardware_snapshot`, `get_event_analytics` |
| 403 | Policy disables output | `require_output()` in analytical engine endpoints |
| 400 | Invalid policy name | `load_routing_policy()` in optimization layer |

---

## 7. Internal Python Function Calls (No HTTP)

These connect modules without HTTP communication:

| Caller | Callee | File | Purpose |
| :--- | :--- | :--- | :--- |
| `analytical_engine/main.py` | `ingestion_layer/models/model.py` | Direct import | Access `InferenceEvent`, `HardwareSnapshot` ORM models |
| `analytical_engine/main.py` | `ingestion_layer/collectors/carbon_api.py` | Direct import | `get_carbon_intensity()` lookup |
| `analytical_engine/main.py` | `calculators/energy.py` | Direct import | `compute_energy()` |
| `analytical_engine/main.py` | `calculators/carbon.py` | Direct import | `compute_carbon()` |
| `analytical_engine/main.py` | `calculators/benchmarks.py` | Direct import | Benchmark computation functions |
| `analytical_engine/main.py` | `policy_filter/policy.py` | Direct import | `get_company_policy`, `filter_events`, `require_output` |
| `optimization_layer/router/route.py` | `classifier/infer.py` | Direct import | `load_classifier()`, `classify()` |
| `optimization_layer/router/route.py` | `predictor/infer.py` | Direct import | `load_predictor()`, `predict()` |
| `optimization_layer/router/route.py` | `forecaster/infer.py` | Direct import | `load_forecaster()`, `predict()` |
| `optimization_layer/router/route.py` | `router/policy.py` | Direct import | `load_routing_policy()` |
| `optimization_layer/common/data.py` | `config.py` | Direct import | `OUT_FULL_DIR`, `EVENTS_CSV`, etc. |
| `optimization_layer/common/splits.py` | `common/data.py` | Direct import | `add_energy_kwh()` |

---

## 8. Frontend API Calls

**Frontend:** `static/js/app.js` and `static/js/charts.js`

**Endpoints called (inferred from architecture):**
- `GET /analytics/summary` — Platform aggregates
- `GET /analytics/benchmarks` — Per-task-type benchmarks
- `GET /analytics/by-model` — Model efficiency rankings
- `GET /analytics/by-provider` — Cross-provider comparison
- `GET /analytics/by-department` — ESG attribution
- `GET /analytics/carbon-trend` — Time-series carbon intensity
- `POST /analytics/simulate` — What-if simulations

**Frontend → Backend connection:**
- `index.html` served at `/dashboard` by root app
- `app.js` makes fetch/XHR calls to analytics endpoints
- CORS enabled on root app for cross-origin requests

**Verification:** Frontend code was not inspected for exact API calls — this is inferred from endpoint structure and frontend file existence.

---

## 9. Component Communication Summary

| Communication Type | Method | Direction | Examples |
| :--- | :--- | :--- | :--- |
| **HTTP API** | FastAPI routes | Client → Server | All `/ingest/*`, `/analytics/*` endpoints |
| **Direct Import** | Python import | Module → Module | Analytical → Ingestion models, collectors |
| **Dependency Injection** | FastAPI `Depends` | Endpoint → Policy/DB | `get_company_policy`, `get_database` |
| **Database** | SQLAlchemy queries | Layer → DB | Ingestion writes, Analytics reads |
| **Static File** | StaticFiles middleware | Root → Client | `/static/*`, `/dashboard` |
| **File-based** | CSV read | Optimization → Synthetic data | `load_events()`, `load_prompts()`, `load_carbon_series()` |
| **No Communication** | None | Optimization → Layers 1/2 | Standalone; not mounted, not imported |

---

## 10. Verification Notes

- **STATICALLY VERIFIED**: All endpoint signatures, dependencies, and internal imports traced through source code inspection.
- **UNVERIFIED**: Whether frontend JavaScript actually calls specific endpoints (only inferred from file existence and architecture).
- **UNVERIFIED**: Whether CORS preflight requests work correctly.
- **UNVERIFIED**: Whether policy dependency resolves correctly at runtime.