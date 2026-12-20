# EcoGen-AI Project Overview

EcoGen-AI is a full-stack carbon footprint tracking, energy monitoring, and what-if optimization platform designed specifically for Generative AI workloads. It solves the critical lack of standardized, real-time auditing of the energy and carbon costs associated with large language model inference.

## Architecture
The platform is organized into a two-layer architecture, managed by a root FastAPI application ([main.py](main.py)):

- **Layer 1: Ingestion & Monitoring (`src/ingestion_layer/`)**: 
  - Intercepts LLM inference invocations via decorators ([collectors/gen_ai_data.py](src/ingestion_layer/collectors/gen_ai_data.py)) or API endpoints ([main.py](src/ingestion_layer/main.py)).
  - Captures runtime, token usage, and power draw (measured or baseline).
  - Integrates with external APIs (WattTime, UK Grid) for real-time regional carbon intensity ([collectors/carbon_api.py](src/ingestion_layer/collectors/carbon_api.py)).
  - Stores data in `ecogen.db` using SQLAlchemy models ([models/model.py](src/ingestion_layer/models/model.py)).
- **Layer 2: Analytical Engine (`src/analytical_engine/`)**: 
  - Reads data from `ecogen.db`.
  - Performs energy computation (kWh) using a two-tier approach: Tier 1 (measured) or Tier 2 (FLOPs-estimation fallback) ([calculators/energy.py](src/analytical_engine/calculators/energy.py)).
  - Calculates carbon footprint (gCO2eq) for Scope 2 (operational) and Scope 3 (embodied) ([calculators/carbon.py](src/analytical_engine/calculators/carbon.py)).
  - Provides benchmarking, ranking, and ESG attribution reports.
- **Policy Layer (`src/policy_filter/`)**: 
  - Sits between Layer 1 and Layer 2, filtering, masking, and gating data based on JSON policy profiles loaded from `/policies/` ([policy.py](src/policy_filter/policy.py)).
- **Executive Dashboard (`/static/`)**: 
  - A frontend dashboard for visualizing KPIs, trends, and provider/department comparisons ([index.html](static/index.html), [js/app.js](static/js/app.js), [js/charts.js](static/js/charts.js)).

## Status Table

| Component | Status | Evidence |
|---|---|---|
| Layer 1 Ingestion | Done | [src/ingestion_layer/main.py](src/ingestion_layer/main.py) |
| Layer 2 Analytics | Done | [src/analytical_engine/main.py](src/analytical_engine/main.py) |
| Policy Filter | Done | [src/policy_filter/policy.py](src/policy_filter/policy.py) |
| Dashboard UI | Done | [static/index.html](static/index.html) |
| Simulator | Done | [src/analytical_engine/main.py](src/analytical_engine/main.py) (simulate endpoint) |

## Tech Stack & Local Run
- **Stack**: Python 3.14+, FastAPI, SQLAlchemy, SQLite, Chart.js, Lucide Icons.
- **Run Locally**:
  ```bash
  uv run uvicorn main:root_app --reload --port 8000
  ```

## Database Schema
`ecogen.db` contains:
- `inference_events`: Stores data about every LLM call (model, tokens, duration, power, carbon intensity, region, cost, etc.) ([models/model.py:10](src/ingestion_layer/models/model.py)).
- `hardware_snapshots`: Stores baseline idle power and hardware metadata for amortization ([models/model.py:35](src/ingestion_layer/models/model.py)).

## Key Formulas
- **Energy (Tier 1)**: `E = ((P_active - P_idle) × runtime_sec × PUE × num_gpus) / 3,600,000` ([calculators/energy.py:50](src/analytical_engine/calculators/energy.py)).
- **Energy (Tier 2)**: FLOPs-based fallback calculation ([calculators/energy.py:76](src/analytical_engine/calculators/energy.py)).
- **Carbon (Scope 2)**: `Scope2_gCO2eq = Energy_kWh × Grid_Carbon_Intensity_gCO2_per_kWh` ([calculators/carbon.py:67](src/analytical_engine/calculators/carbon.py)).
- **Carbon (Scope 3)**: Amortized manufacturing carbon ([calculators/carbon.py:73](src/analytical_engine/calculators/carbon.py)).

## Gaps, TODOs, Risks
- **Risks**: Heavy dependency on external carbon intensity APIs (WattTime, UK Grid) which could introduce latency or data gaps; FLOPs estimation in Tier 2 is an approximation and less accurate than measured power.
- **TODOs**: Implement more robust error handling for external API calls in `collectors/carbon_api.py`.
