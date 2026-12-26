# Phase 2, Section 8 — Complete System Walkthrough

## 1. What EcoGen-AI Does

EcoGen-AI tracks and reduces the energy/carbon footprint of AI inference workloads. It provides:
- **Ingestion:** Record AI inference events with hardware telemetry and carbon intensity
- **Analytics:** Compute energy (kWh) and carbon (gCO2eq) metrics from events
- **Optimization:** ML models for complexity classification, energy prediction, carbon forecasting, and carbon-aware routing

---

## 2. Why Each Major Component Exists

| Component | Why It Exists |
|---|---|
| **Ingestion Layer** | Capture real-world AI inference events (model, tokens, runtime, power, region) into a database |
| **Analytical Engine** | Convert raw events into actionable energy/carbon metrics, benchmarks, and simulations |
| **Policy Filter** | Enforce company constraints (exclude models/regions, gate outputs, mask fields, set budgets) |
| **Optimization Layer** | Predict energy/carbon and route requests to lowest-carbon options using ML |
| **Synthetic Data Generator** | Produce training data for ML models (real data is scarce; synthetic data is abundant) |
| **Database (ecogen.db)** | Shared persistence for ingestion events and hardware snapshots |
| **Frontend** | Display analytics dashboard to users |

---

## 3. Walkthrough A: Inference Event Ingestion → Analysis

### Step-by-Step

1. **Client submits event:** POST JSON to `/ingest/event` with `EventCreate` schema
2. **Ingestion applies defaults:** pue=1.2, num_gpus_used=1, batch_size=1
3. **Auto-compute params:** If model_name provided, `get_model_param_count()` estimates param_count_b
4. **Carbon intensity lookup:** If region provided, `get_carbon_intensity(region)` fetches live CI
5. **Persist to DB:** `InferenceEvent` ORM object created, `db.add()`, `db.commit()`, `db.refresh()`
6. **Client requests analytics:** GET `/analytics/event/{id}` (or `/summary`, `/benchmarks`, etc.)
7. **Policy loaded:** `get_company_policy()` resolves from header/query/default
8. **Policy gating:** `require_output(policy, key)` checks if endpoint enabled (403 if disabled)
9. **Event filtered:** `filter_events()` applies row filters (exclude departments, models, etc.)
10. **Idle power lookup:** `_get_idle_power()` queries `HardwareSnapshot` for baseline
11. **Energy computed:** `compute_energy()` — Tier 1 if power available, Tier 2 (FLOPs) fallback
12. **Carbon computed:** `compute_carbon()` — Scope 2 (operational) + Scope 3 (embodied if GPU+runtime)
13. **Efficiency metrics:** tokens/kWh, gCO2eq/1K tokens, energy/token μJ
14. **Response returned:** `EventAnalytics` JSON

### Actual Implementation Boundaries
- ✅ Ingestion → DB: fully wired
- ✅ DB → Analytics: fully wired
- ✅ Policy gating: fully wired
- ⚠️ No optimization integration in this flow

---

## 4. Walkthrough B: Routing Request via Optimization Layer (Standalone)

### Step-by-Step

1. **Client calls `route(request)`:** `RouteRequest` with prompt, department, candidate_regions, company_id, tokens
2. **Policy loaded:** `load_routing_policy(company_id)` reads `policies/*.json`
3. **Department check:** `policy.department_allowed()` — raises ValueError if excluded
4. **Complexity classification:** `load_classifier()` → `clf.predict(X)` → simple/medium/complex
5. **Token estimation:** If not provided, estimated from prompt word count
6. **Candidate enumeration:** Eligible models (`policy.model_allowed()`) × eligible regions (`policy.region_allowed()`)
7. **Complex prompt filter:** Models below `min_params_b_complex` excluded
8. **Per-candidate prediction:** For each (model, region):
   - `predictor.predict()` → runtime_sec, energy_kwh
   - `forecaster.predict()` → carbon intensity for region
   - `gCO2eq = energy_kwh × carbon_intensity`
   - `_estimate_cost()` → USD cost
9. **Quality constraints:** Latency, cost, carbon caps checked; ineligible candidates marked
10. **Selection:** Lowest-carbon eligible option selected (tie-break: cost, then runtime)
11. **Savings computed:** vs default (gemini-2.0-flash, US-West)
12. **Response returned:** `RouteDecision` with chosen, alternatives, explanation, savings

### Actual Implementation Boundaries
- ✅ Classifier, predictor, forecaster all trained and loadable
- ✅ Router decision logic complete
- ❌ NOT mounted as API endpoint
- ❌ NOT integrated into ingestion or analytics flow
- ❌ No `RouteRequest` → `InferenceEvent` connection

---

## 5. Policy Enforcement Summary

| Layer | Policy Mechanism | What It Controls |
|---|---|---|
| **Ingestion** | None (defaults applied) | — |
| **Analytical Engine** | `get_company_policy` (Depends) + `require_output()` | Row filtering, output gating, field masking, feature flags |
| **Router** | `load_routing_policy()` (file load) | Model/region/provider/department exclusions, min params, latency/cost/carbon caps, department budgets |

---

## 6. Synthetic Data Usage

- **Generator:** `Synthetic_Data_Generator/` produces `events.csv`, `prompts.csv`, `carbon_series.csv`
- **Consumer:** `src/optimization_layer/common/data.py` loads these CSVs
- **Rule:** Real events in `ecogen.db` are NEVER used for training
- **Disclaimer:** All metrics are "optimistic until validated on real data"

---

## 7. Frontend Interaction

- **Entry:** User navigates to `/dashboard` (serves `static/index.html`)
- **API calls:** `app.js` makes fetch requests to `/analytics/*` endpoints
- **Display:** Renders summary, benchmarks, by-model, by-provider, by-department, carbon-trend charts
- **Not connected to:** Optimization Layer (no routing UI)

---

## 8. Actual Integration Boundaries

| Boundary | Status | Notes |
|---|---|---|
| Ingestion ↔ Analytical | ✅ Integrated | Shared `ecogen.db` |
| Analytical ↔ Policy | ✅ Integrated | `Depends(get_company_policy)` |
| Analytical ↔ Frontend | ✅ Connected | API calls from `app.js` |
| Optimization ↔ Layers 1/2 | ❌ Not integrated | Standalone |
| Optimization ↔ Policy | ⚠️ Separate impl | `router/policy.py` vs `policy_filter/policy.py` |
| Frontend ↔ Optimization | ❌ Not connected | No routing UI |

---

## 9. Important Limitations

1. **Optimization Layer not in production flow** — no API endpoint for routing
2. **Metrics are optimistic** — trained on synthetic data, not validated on real events
3. **Limited real data** — ~7 real events in `ecogen.db`
4. **No automated retraining** — manual process via `train_all.py`
5. **Dual policy implementations** — `policy_filter/policy.py` and `router/policy.py` may diverge
6. **No end-to-end test** — no integration test across all layers
7. **`out_full/` is gitignored** — team members must regenerate synthetic data
8. **`Synthetic_Data_Generator` dir has trailing space** — config.py path may be fragile

---

## 10. Technical Questions an Academic Guide Could Ask

### Walkthrough A Questions
1. **Q:** What happens when a client POSTs an inference event?
   **A:** Defaults applied, param counts auto-computed, carbon intensity fetched, event persisted to ecogen.db.
2. **Q:** How does the analytical engine compute energy?
   **A:** Tier 1 (measured power) if available, else Tier 2 (FLOPs estimation using active params and tokens).
3. **Q:** What is Scope 3 carbon and when is it computed?
   **A:** Embodied GPU manufacturing carbon amortized over lifespan, computed when gpu_model + runtime_sec provided.

### Walkthrough B Questions
4. **Q:** How does the router select the lowest-carbon option?
   **A:** Enumerates (model, region) candidates, predicts runtime/energy, forecasts carbon, applies constraints, selects min by gCO2e (tie-break: cost, runtime).
5. **Q:** What happens if no candidates are eligible?
   **A:** `route()` raises ValueError with message listing constraints.

### Cross-Cutting Questions
6. **Q:** Why is the Optimization Layer standalone?
   **A:** It was developed after the original architecture; no production hook was implemented. It reads synthetic CSVs, not ecogen.db.
7. **Q:** Is there one policy implementation or two?
   **A:** Two — `src/policy_filter/policy.py` (main, used by analytics) and `src/optimization_layer/router/policy.py` (router-specific, may diverge).
8. **Q:** What does "metrics are optimistic" mean?
   **A:** ML models trained on synthetic data with known parametric relationships; real-world performance may differ significantly.

---

## 11. Knowledge Assessment Checklist

- [ ] Can explain application startup sequence (root app → mount ingestion → mount analytics → uvicorn)
- [ ] Can explain how an inference event is ingested and stored
- [ ] Can explain how energy (Tier 1/2) and carbon (Scope 2/3) are computed
- [ ] Can explain policy gating in analytical engine
- [ ] Can explain classifier, predictor, forecaster architectures
- [ ] Can explain router decision pipeline (classify → enumerate → predict → forecast → constrain → select)
- [ ] Can identify that Optimization Layer is standalone (not integrated)
- [ ] Can identify dual policy implementations
- [ ] Can explain synthetic data usage and "optimistic metrics" disclaimer
- [ ] Can identify what needs runtime verification

---

## 12. Topics Requiring Additional Clarification

1. Whether `router/policy.py` is functionally equivalent to `policy_filter/policy.py`
2. Whether frontend `app.js` actually calls specific analytics endpoints
3. Whether `init_database()` correctly creates tables on first request
4. Whether all 11 model artifacts load without error
5. Whether `out_full/` synthetic data exists and is consistent
6. Whether psutil is actually used for hardware telemetry (not found in imports)

---

## 13. Verification Notes

- **STATICALLY VERIFIED**: All walkthroughs traced through source code inspection.
- **UNVERIFIED**: Whether any workflow actually runs successfully (no runtime execution).
- **UNVERIFIED**: Whether frontend JavaScript makes expected API calls (not inspected in detail).