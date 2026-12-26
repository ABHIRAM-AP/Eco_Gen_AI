# EcoGen-AI Optimization Layer (Layer 3)

> **This package is the Layer 3 optimization layer.** It provides ML-powered
> optimization on top of the tracking system (Layers 1/2): model routing,
> carbon-aware routing and region routing. Mid-level model training: real models,
> trained and evaluated against baselines, not hardcoded rules.

## Overview

Organizations get a full tracking system plus an intelligence layer that reduces
their energy, carbon and cost. The layer sits between the event tracking (Layer 1)
and the analytical engine (Layer 2), adding ML-powered optimization decisions
without modifying existing code paths.

Metrics below are **optimistic** — trained on synthetic data that learns the
generator's physics-style simulator rules. Real events from `ecogen.db` (~7 events)
must be held out for final validation. See the [Honesty](#honesty) section.

## Components (in recommended implementation order)

Each component lives in `src/optimization_layer/<component>/` and can be trained,
evaluated, and used for inference independently.

### 1. Complexity Classifier

**Goal:** Predict prompt complexity `simple | medium | complex` from prompt text
(+ task_type).

- **Baseline:** TF-IDF + logistic regression.
- **Final:** Same feature pipeline with gradient boosting
  (LightGBM if installed, else `HistGradientBoostingClassifier`).
- **Metrics:** accuracy, macro-F1, confusion matrix, baseline vs final.
- **Data:** `prompts.csv` (event_id, prompt, complexity, cluster_id,
  is_duplicate_of).
- **Artifacts:** `classifier_baseline.joblib`, `classifier_final.joblib`,
  `classifier_metadata.json`.

### 2. Energy / Latency Predictor

**Goal:** Predict `runtime_sec` and `energy_kwh` from model, GPU, tokens and
region.

- **Baseline:** Linear regression.
- **Final:** LightGBM (fallback: sklearn `HistGradientBoostingRegressor`).
- **Energy formula:** Layer 2 Tier 1 `(power_draw_watts × pue × runtime_sec ×
  num_gpus / 3.6e6)` kWh — **reused from the repo**, not re-derived.
- **Metrics:** MAE, MAPE, R², feature importances, prediction intervals per
  target.
- **Data:** Full events CSV (20 columns).
- **Artifacts:** `predictor_runtime_sec.joblib`, `predictor_energy_kwh.joblib`,
  `predictor_metadata.json`.

### 3. Carbon Forecaster

**Goal:** Hourly carbon intensity per region, 24h and 48h horizons.

- **Baselines:** persistence (last observed) and seasonal-naive (same hour
  previous day).
- **Model:** LightGBM (fallback: `HistGradientBoostingRegressor`) with lag
  features, hour-of-day, day-of-week, and region (one-hot).
- **Rolling-origin evaluation** compared against baselines per region.
- **Metrics:** MAE and MAPE per region vs baselines. If model does not beat
  seasonal-naive, this is reported honestly.
- **Data:** `carbon_series.csv` (timestamp, region,
  carbon_intensity_gco2_per_kwh).
- **Artifacts:** `forecaster_24h.joblib`, `forecaster_48h.joblib`,
  `forecaster_metadata.json`.

### 4. Router

**Goal:** Given `{prompt, department, candidate_regions, company_id}`, return
the lowest-carbon (model, region) option within quality constraints.

- **Flow:**
  1. load company policy → classify complexity → enumerate (model, region)
     options → predict energy/latency → forecast carbon → compute gCO2e and cost
     per option → choose lowest-carbon option within quality constraints
  2. Policy exclusions are **never** chosen; complex prompts never fall below
     configurable minimum model size.
- **Input:** `{prompt, department, candidate_regions, company_id, tokens_in,
  tokens_out, task_type}`
- **Output:** chosen model/region + explanation + alternatives + estimated
  savings vs default model/region.
- **Tested with:** default and strict policies.
- **Artifacts:** Depends on underlying model/forecaster checkpoints.

### 5. Prompt Optimizer (small, rule-based)

- Trim whitespace/boilerplate, suggest shorter equivalents, estimate tokens,
  energy and carbon saved via the predictor.
- Implemented as simple rule-based heuristics (no ML dependency).
- Not yet fully integrated; see TODO in PLAN.md.

## Data Flow Diagram (Mermaid)

```mermaid
flowchart TD
    A[Input: prompt, department, candidate_regions, company_id] --> B{load policy}
    B -->|excluded| C[skip excluded models/regions]
    C --> D[classify complexity: simple|medium|complex]
    D --> E[enumerate (model, region) candidates]
    E --> F[predict runtime + energy via GradientBoosting]
    F --> G[forecast carbon per region via GB with lags/hod/dow]
    G --> H[compute gCO2e = energy × carbon_intensity]
    H --> I[cost per option via model pricing / GPU-hour]
    I --> J{eligibility: quality constraints?}
    J--no--> K[reject option, reason logged]
    J--yes--> L[choose lowest-carbon eligible option]
    L --> M[decision + explanation + alternatives]
    M --> N[estimated savings vs default model/region]
```

## How to Run

### Install dependencies (one-time)

```bash
uv add scikit-learn pandas numpy joblib lightgbm  # core + LightGBM
uv add --dev pytest  # testing
```

The project `pyproject.toml` and `requirements.txt` are already updated.

### Train all models

```bash
python -m src.optimization_layer.train_all
```

This runs each component in sequence and saves artifacts under
`src/optimization_layer/models/`.

### Evaluate all models and write report

```bash
python -m src.optimization_layer.evaluate_all
```

This writes `src/optimization_layer/reports/report.md` with metric tables and
PNG charts under `src/optimization_layer/reports/`.

### Demo: route 5 sample prompts

```bash
python -m src.optimization_layer.demo_route
```

See `demo_route.py` for the default 5-prompt demo.

## Honesty

> **Models are trained on synthetic data.** The synthetic data is generated from
> a physics-style simulator with known parametric relationships (e.g.,`
> runtime ∝ tokens_out / gpu_speed`, `carbon = base × daily_cycle × noise`).
> Any model trained on this data will learn these exact functional forms.

> **Metrics are optimistic** until validated on real data from `ecogen.db`
> (~7 real events, never used for training). Every README and report must say
> metrics are optimistic until validated on real data.

> **How to retrain on real data:**
> 1. Use a copy of `ecogen.db` — never write to the production database.
> 2. Replace training data with real events from the DB.
> 3. Adjust feature pipelines to match real-world schemas.
>
> **How to regenerate the training data:**
> ```bash
> cd Synthetic_Data_Generator
> python -m generate --events 50000 --days 90 --seed 42 --output-dir ./out_full
> ```
> The `out_full/` folder is gitignored; regenerate as needed.

## Project Layout

```
src/optimization_layer/
├── __init__.py
├── config.py              # paths, seeds, constants, optional-dependency flags
├── common/
│   ├── __init__.py
│   ├── data.py            # load events/prompts/carbon, add energy_kwh
│   └── splits.py          # time-based train/val/test splits
├── classifier/
│   ├── __init__.py
│   ├── model.py           # BaselineClassifier + FinalClassifier + pipeline
│   ├── train.py           # train + persist
│   ├── evaluate.py        # accuracy/macro-F1/confusion matrix
│   ├── infer.py           # single / batch classify
│   └── test_classifier.py
├── predictor/
│   ├── __init__.py
│   ├── model.py           # LatencyEnergyPredictor (runtime + energy)
│   ├── train.py           # train + persist
│   ├── evaluate.py        # MAE/MAPE/R2 per target
│   ├── infer.py           # predict runtime + energy for a config
│   └── test_predictor.py
├── forecaster/
│   ├── __init__.py
│   ├── model.py           # CarbonForecaster (24h / 48h horizons)
│   ├── train.py           # train + persist
│   ├── evaluate.py        # rolling-origin MAE/MAPE per region
│   ├── infer.py           # forecast carbon intensity horizon ahead
│   └── test_forecaster.py
├── router/
│   ├── __init__.py
│   ├── policy.py          # RoutingPolicy from company JSON policies
│   ├── route.py           # core route() function
│   └── test_router.py    (planned)
├── train_all.py           # train every component
├── evaluate_all.py        # evaluate every component, write report.md + PNGs
├── demo_route.py          # 5 sample prompts through route()
├── PLAN.md              # workflow plan (Step 1 approval)
├── README.md              # this file
├── models/              # trained joblib artifacts (gitignored)
└── reports/             # report.md + PNG charts (gitignored)
└── README.md
```

## /route Endpoint (optional hook)

A thin FastAPI route `/route` accepting `{prompt, department,
candidate_regions, company_id}` can be mounted alongside `/ingest` and
`/analytics`. It calls `optimization_layer.router.route()` behind a feature
flag defaulting to **OFF**, so Layers 1/2 are unchanged unless explicitly
enabled. The hook location and exact integration are proposed after core Layer 3
review; no protected code in `src/` is modified.

## Dashboard Proposal (not implemented)

Surface router decisions and estimated savings in the existing `static/` dashboard:
a "Routing" panel showing last decision, chosen model/region, estimated gCO2e/cost
saved vs default, and a savings trend chart fed from a new
`/analytics/router-savings` endpoint (read-only logging of route() decisions to
a separate table, not ecogen.db).

## License

Part of the EcoGen-AI project. Synthetic data generator:
`Synthetic_Data_Generator/README.md`.
