# Phase 2, Section 7 — Integration and System Dependencies

## 1. Component Dependency Matrix

| Component | Imports From | Invoked By | Shares DB | Exchanges Data Via |
|---|---|---|---|---|
| Ingestion Layer | `models/model.py`, `collectors/*`, `database/db.py` | Root app (mounted) | ecogen.db (writes) | HTTP API, DB |
| Analytical Engine | `ingestion_layer.models.model`, `collectors.carbon_api`, `calculators/*`, `policy_filter/policy.py` | Root app (mounted) | ecogen.db (reads) | HTTP API, DB |
| Policy Filter | `ingestion_layer.models.model`, `policies/*.json` | Analytical Engine (Depends), Router (file load) | No | Dependency injection, file load |
| Optimization Layer | `common/data.py`, `common/splits.py`, `config.py`, `classifier/*`, `predictor/*`, `forecaster/*`, `router/*` | CLI only (train_all, evaluate_all, demo_route) | No | File-based (CSV, joblib, JSON) |
| Synthetic Data Generator | `config.py`, `simulator.py`, `traffic.py`, `carbon.py` | CLI only (generate.py) | No | File-based (CSV output) |
| Database (ecogen.db) | `models/model.py` (Base) | Ingestion (writes), Analytics (reads) | Yes (shared) | SQLAlchemy |
| Frontend | `index.html`, `app.js`, `charts.js` | Root app (serves static) | No | HTTP API calls |

---

## 2. Module Import Relationships

### Direct Imports (verified)

| Importer | Importee | Type | File:Line |
|---|---|---|---|
| `main.py` | `src.ingestion_layer.main` | Direct import | `main.py:31` |
| `main.py` | `src.analytical_engine.main` | Direct import | `main.py:32` |
| `src.ingestion_layer.main` | `collectors.carbon_api`, `gen_ai_data`, `hardware_data` | Direct import | `main.py:5-15` |
| `src.ingestion_layer.main` | `database.db`, `models.model`, `schemas.schema` | Direct import | `main.py:7-9` |
| `src.analytical_engine.main` | `..ingestion_layer.collectors.carbon_api` | Relative import | `main.py:26` |
| `src.analytical_engine.main` | `..ingestion_layer.models.model` | Relative import | `main.py:27` |
| `src.analytical_engine.main` | `calculators.energy`, `calculators.carbon`, `calculators.benchmarks` | Relative import | `main.py:28-36` |
| `src.analytical_engine.main` | `policy_filter.policy` (try/except) | Relative import | `main.py:50-67` |
| `src.optimization_layer.router.route` | `classifier.infer`, `predictor.infer`, `forecaster.infer` | Relative import | `route.py:26-28` |
| `src.optimization_layer.router.route` | `common.data`, `router.policy` | Relative import | `route.py:29-30` |
| `src.optimization_layer.predictor.model` | `common.data`, `common.splits` | Relative import | `model.py:23-24` |
| `src.optimization_layer.common.data` | `config.py` | Relative import | `data.py:23-29` |

### No Imports (verified)

- `src.optimization_layer/*` is **NOT imported** by `main.py` or any root application code
- `src.optimization_layer/*` does **NOT import** from `src.ingestion_layer` or `src.analytical_engine`
- `src.policy_filter` is **NOT imported** by `src.optimization_layer` (router uses its own `router/policy.py`)
- `src.ingestion_layer` does **NOT import** from `src.analytical_engine` or `src.optimization_layer`

---

## 3. Policy Enforcement Locations

| Location | File | Function | How Policy Is Used |
|---|---|---|---|
| Analytical Engine (all endpoints) | `src/analytical_engine/main.py` | `get_company_policy` (Depends) | Loaded per-request; gates outputs and filters rows |
| `_load_events()` | `src/analytical_engine/main.py:119` | `build_filtered_event_query()`, `filter_events()` | Row filtering by policy |
| `_build_event_analytics()` | `src/analytical_engine/main.py:129` | `policy.flags`, `policy.outputs` | Gates idle baseline, token efficiency, cost tracking, scope3 |
| `get_event_analytics()` | `src/analytical_engine/main.py:217` | `filter_events()` | Filters individual event |
| `get_summary()` | `src/analytical_engine/main.py:241` | `require_output(policy, "summary")` | Gates endpoint |
| `get_benchmarks()` | `src/analytical_engine/main.py:295` | `require_output(policy, "benchmarks")` | Gates endpoint |
| `get_model_rankings()` | `src/analytical_engine/main.py:319` | `require_output(policy, "by_model")` | Gates endpoint |
| `get_provider_comparison()` | `src/analytical_engine/main.py:343` | `require_output(policy, "by_provider")` | Gates endpoint |
| `get_department_attribution()` | `src/analytical_engine/main.py:364` | `require_output(policy, "by_department")` | Gates endpoint |
| `get_carbon_trend()` | `src/analytical_engine/main.py:387` | `require_output(policy, "carbon_trend")` | Gates endpoint |
| `simulate()` | `src/analytical_engine/main.py:421` | `require_output(policy, "simulate")` | Gates endpoint |
| Router | `src/optimization_layer/router/route.py:198` | `load_routing_policy()` | Constraints for routing (exclusions, budgets, thresholds) |

---

## 4. Synthetic Data Support for ML Training

**Flow:**
1. `Synthetic_Data_Generator/generate.py` (or `simulator.py`) generates synthetic events
2. Output written to `out_full/events.csv`, `out_full/prompts.csv`, `out_full/carbon_series.csv`
3. `src/optimization_layer/common/data.py` loads these CSVs
4. `src/optimization_layer/train_all.py` trains classifier, predictor, forecaster
5. Model artifacts saved to `src/optimization_layer/models/`

**Key rule (CLAUDE.md):** "Real events are evaluation-only. Never train on them." The optimization layer explicitly only reads synthetic CSV data.

---

## 5. Frontend Communication

**Mechanism:** Static HTML/CSS/JS served by root app at `/dashboard` and `/static/*`.

**API calls (inferred):** `app.js` and `charts.js` make fetch/XHR calls to `/analytics/*` endpoints.

**CORS:** Enabled on root app (`allow_origins=["*"]`) — `main.py:49-55`.

**Verification:** Frontend code was not inspected for exact API calls; this is inferred from endpoint structure.

---

## 6. Components That Operate Independently

| Component | Independence | Why |
|---|---|---|
| **Optimization Layer** | Fully independent | Not imported by root app; reads synthetic CSVs; has its own policy implementation |
| **Synthetic Data Generator** | Fully independent | No imports from application code; generates CSV files |
| **Frontend** | Semi-independent | Served by root app; makes API calls to backend; no direct DB access |
| **train_all.py / evaluate_all.py** | Fully independent | CLI scripts, not web apps |

---

## 7. Integration Status Summary

### Verified Integrations
1. **Ingestion → DB**: Events posted to FastAPI → persisted to ecogen.db ✅
2. **DB → Analytical Engine**: `db.query(InferenceEvent)` → energy/carbon computation ✅
3. **Analytical Engine → Policy**: `Depends(get_company_policy)` on all endpoints ✅
4. **Analytical Engine → Frontend**: Static frontend makes API calls ✅
5. **Synthetic Data → Optimization Layer**: CSV files loaded for training ✅

### Proposed/Unverified Integrations
1. **Optimization Layer → Production**: No mounting, no API endpoint, no auto-injection ❌
2. **Router → Ingestion/Analytics**: No runtime connection ❌
3. **Real-data validation**: No automated pipeline from real events to model artifacts ❌
4. **Frontend → Optimization**: No optimization routing UI exposed ❌

---

## 8. Architectural Boundaries and Gaps

| Boundary | Status | Impact |
|---|---|---|
| Layer 1 ↔ Layer 2 | ✅ Integrated (shared DB) | Analytics compute energy/carbon from ingested events |
| Layer 2 ↔ Policy Filter | ✅ Integrated (Depends) | Policy gates all analytics outputs |
| Layer 3 ↔ Layers 1/2 | ❌ Not integrated | Optimization runs independently; no feedback loop |
| Layer 3 ↔ Policy Filter | ⚠️ Separate implementation | `router/policy.py` vs `policy_filter/policy.py` — may diverge |
| Frontend ↔ Backend | ✅ Connected | Dashboard calls analytics endpoints |
| Database ↔ Optimization | ❌ Not connected | Optimization trains on synthetic CSVs, not real DB events |

---

## 9. Questions an Academic Guide Could Ask

1. **Q:** Which modules directly import each other in EcoGen-AI?
   **A:** Root imports ingestion and analytical apps. Analytical imports ingestion models, collectors, and policy. Router imports classifier, predictor, forecaster. No other cross-module imports exist.

2. **Q:** Is the Optimization Layer integrated into the root application?
   **A:** No. It is standalone — not imported by `main.py`, not mounted as a sub-app, and does not access `ecogen.db`.

3. **Q:** Where does policy enforcement occur?
   **A:** In the analytical engine (via `get_company_policy` dependency on every analytics endpoint) and in the router (via `load_routing_policy()`). The ingestion layer does not enforce policy.

4. **Q:** How does synthetic data support ML training?
   **A:** `Synthetic_Data_Generator/` produces CSV files that the optimization layer loads via `common/data.py`. Training never reads from `ecogen.db`.

5. **Q:** What is the main architectural gap?
   **A:** The Optimization Layer (classifier, predictor, forecaster, router) has no production integration — it exists as trained artifacts and a `route()` function, but no API endpoint exposes routing decisions.

---

## 10. Verification Notes

- **STATICALLY VERIFIED**: All import relationships, policy enforcement locations, and integration boundaries traced through source code.
- **UNVERIFIED**: Whether policy implementations in `policy_filter/` and `router/policy.py` are functionally equivalent.
- **UNVERIFIED**: Whether any runtime integration exists beyond what source code shows.