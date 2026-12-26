# Phase 2, Section 3 — End-to-End Data Flow

## 1. Workflow A: Inference Event Ingestion → Analysis

### Step 1: Event Submission
- Client POSTs JSON to `/ingest/event` (or `/event`).
- Request body validated against `EventCreate` schema (`src/ingestion_layer/schemas/schema.py`).

### Step 2: Default Value Handling
- `log_event()` in `src/ingestion_layer/main.py` (lines 28-52) applies defaults:
  - `pue` → 1.2 if None
  - `num_gpus_used` → 1 if None
  - `batch_size` → 1 if None
  - `param_count_b` → estimated via `get_model_param_count()` if None
  - `active_param_count_b` → estimated via `get_active_param_count()` if None

### Step 3: Carbon Intensity Lookup
- If `region` is provided, `get_carbon_intensity(region)` fetches live carbon intensity.
- Stored in `db_event.carbon_intensity`.

### Step 4: Database Persistence
- `InferenceEvent` ORM object created with all fields.
- `db.add(db_event)` → `db.commit()` → `db.refresh(db_event)`.
- Row stored in `ecogen.db` `inference_events` table.

### Step 5: Analytical Retrieval
- Client GETs `/analytics/event/{id}` (or `/analytics/summary`, etc.).
- Analytical engine queries `InferenceEvent` via `build_filtered_event_query()` (policy-filtered).

### Step 6: Policy Filtering
- `filter_events()` applies row filters (include/exclude departments, models, etc.).
- `require_output()` gates endpoint if policy disables it (403).

### Step 7: Energy Calculation
- `compute_energy()` in `src/analytical_engine/calculators/energy.py`:
  - Tier 1: `energy_kwh = power_draw_watts × pue × runtime_sec / 3.6e6`
  - Tier 2 (fallback): FLOPs-based estimate if `power_draw_watts` is None.

### Step 8: Carbon Calculation
- `compute_carbon()` in `src/analytical_engine/calculators/carbon.py`:
  - Scope 2: `gCO2eq = energy_kwh × carbon_intensity_gco2_per_kwh`
  - Scope 3 (optional): Embodied carbon from GPU model + install date.

### Step 9: Response Assembly
- `_build_event_analytics()` constructs `EventAnalytics` with energy, carbon, efficiency metrics.
- Returned as JSON to client.

---

## 2. Workflow B: Standalone Optimization Routing

### Step 1: Client Calls `route(request)`
- `RouteRequest` dataclass in `src/optimization_layer/router/route.py` (lines 65-74).

### Step 2: Policy Loading
- `load_routing_policy(company_id)` loads policy from `policies/` JSON.

### Step 3: Prompt Classification
- Classifier loaded via `load_classifier()` (from `src/optimization_layer/classifier/infer.py`).
- `predict(X)` returns `simple | medium | complex`.

### Step 4: Candidate Enumeration
- Eligible models filtered by `policy.model_allowed()`.
- Eligible regions filtered by `policy.region_allowed()`.
- Complex prompts: models below `policy.min_params_b_complex` excluded.

### Step 5: Per-Candidate Prediction
- For each (model, region):
  - Predictor infers `runtime_sec` and `energy_kwh` (from `src/optimization_layer/predictor/infer.py`).
  - Forecaster forecasts carbon intensity for region (from `src/optimization_layer/forecaster/infer.py`).
  - `gCO2eq = energy_kwh × carbon_intensity`.
  - Cost estimated via `_estimate_cost()`.

### Step 6: Quality Constraints
- Latency cap, cost cap, carbon cap checked per candidate.
- Ineligible candidates marked with reason.

### Step 7: Selection
- Lowest-carbon eligible option selected (tie-break: cost, then runtime).
- `RouteDecision` returned with chosen, alternatives, explanation, savings vs default.

---

## 3. Data Flow Diagram

```mermaid
flowchart LR
    subgraph "Workflow A: Ingestion → Analytics"
        direction LR
        A1["POST /ingest/event"] --> A2["Apply defaults"]
        A2 --> A3["Carbon intensity lookup"]
        A3 --> A4["Persist to ecogen.db"]
        A4 --> A5["GET /analytics/event/{id}"]
        A5 --> A6["Policy filter"]
        A6 --> A7["Energy calc (Tier 1/2)"]
        A7 --> A8["Carbon calc (Scope 2/3)"]
        A8 --> A9["Return EventAnalytics JSON"]
    end

    subgraph "Workflow B: Standalone Optimization Routing"
        direction LR
        B1["route(request)"] --> B2["Load policy"]
        B2 --> B3["Classify complexity"]
        B3 --> B4["Enumerate candidates"]
        B4 --> B5["Predict runtime/energy"]
        B5 --> B6["Forecast carbon"]
        B6 --> B7["Apply constraints"]
        B7 --> B8["Select lowest-carbon"]
        B8 --> B9["Return RouteDecision"]
    end

    style A4 fill:#ddd
    style A5 fill:#ddd
    style B1 fill:#ccc,stroke-dasharray:5 5
```

---

## 4. Key Observations

1. **Workflow A and Workflow B are independent** — they do not share data at runtime.
2. **Workflow A** uses ecogen.db; **Workflow B** uses synthetic CSVs and model artifacts.
3. **Policy filtering** is the only shared concept (but different implementations: `src/policy_filter/policy.py` vs `src/optimization_layer/router/policy.py`).
4. **Energy formula reuse**: Workflow B's predictor reuses Layer 2 Tier 1 formula via `common.data.add_energy_kwh()` — code reuse, not runtime integration.

---

## 5. Verification Notes

- **STATICALLY VERIFIED**: Both workflows traced through source code inspection.
- **UNVERIFIED**: Whether Workflow A actually works end-to-end (no runtime execution).
- **UNVERIFIED**: Whether Workflow B actually works end-to-end (no runtime execution).
