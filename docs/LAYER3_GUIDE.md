# EcoGen-AI — Layer 3 (Optimization) Guide

Read-only study guide. No code was changed and no models were retrained while writing this. Every claim is taken from the actual source files under `src/optimization_layer/` or from a read-only run of the existing tests/model. Metrics are computed on synthetic data and are **optimistic until validated on real data**.

## 1. Overview

Layer 3 is the **optimization layer**. It does two things:

1. **Latency/energy predictor** — given a hypothetical inference event (model, task type, tokens, GPU, region, …) it predicts `latency_sec` and `energy_Wh`.
2. **Carbon forecaster** — for a region, it predicts hourly grid carbon intensity (`gCO2/kWh`) for the next 24 hours and reports the greenest (lowest-carbon) forecast hour.

Both are exposed as a standalone FastAPI service in `src/optimization_layer/api.py`, mounted by `main.py` at the `/optimize` path.

### How it connects to Layers 1 and 2

- **Layer 1** (`src/ingestion_layer/`) intercepts LLM calls and writes `InferenceEvent` rows to `ecogen.db`. Columns: `id, model_name, task_type, tokens_in, tokens_out, runtime_sec, power_draw_watts, carbon_intensity, region, timestamp, provider, pue, gpu_model, num_gpus_used, batch_size, cost_usd, department, use_case, param_count_b, active_param_count_b`. Synthetic rows have `use_case` prefixed `syn_`.
- **Layer 2** (`src/analytical_engine/`) reads those events from `ecogen.db` and computes energy (`kWh`) and carbon (`gCO2eq`) using the Layer 2 formulas (Tier 1 measured power, Tier 2 FLOPs fallback; Scope 2 operational + Scope 3 embodied).
- **Layer 3** does **not** read `ecogen.db`. It reads the synthetic CSV files produced by `Synthetic_Data_Generator/out_full/` (`events.csv` and `carbon_series.csv`). It is read-only: it never writes to `ecogen.db` and never edits Layer 1 or Layer 2 code. Layer 1 is unchanged — new events are not automatically routed through Layer 3; Layer 3 is called on demand.

ML terms used below, defined once:
- **ML (machine learning)**: the algorithm learns patterns from data instead of following fixed rules.
- **Regression**: predicting a number (e.g. seconds, watt-hours).
- **MAE (mean absolute error)**: average size of prediction errors, in the same units as the target. Lower is better.
- **R²**: fraction of variance explained, 0 to 1. Higher is better.
- **One-hot encoding**: turning a text category into several 0/1 columns, one per category.
- **Train/test split**: train on older rows, test on newer rows, to estimate performance on unseen data.
- **Time-based split**: split ordered by time, never shuffled/random.
- **Baseline**: a simple rule used as a comparison point for an ML model.
- **Data leakage**: accidentally giving the model information it would not have at prediction time (e.g. future values).
- **Overfitting**: memorizing training data so it does not generalize to new data.

### Mermaid data flow

```mermaid
flowchart LR
    subgraph L1["Layer 1 — Ingestion (src/ingestion_layer)"]
    E1[LLM call] --> E2[(inference_events in ecogen.db)]
    end

    subgraph L2["Layer 2 — Analytics (src/analytical_engine)"]
    E2 --> A1[energy kWh + carbon gCO2eq]
    end

    subgraph GEN["Synthetic_Data_Generator/out_full/"]
    EV[(events.csv)] --- CS[(carbon_series.csv)] --- PM[(prompts.csv — not used by L3)]
    end

    subgraph L3["Layer 3 — Optimization (src/optimization_layer)"]
    EV --> PF[predictor/features.py]
    PF --> PT[predictor/predictor.py]
    PT --> M[(models/predictor.joblib — gitignored)]
    CS --> FC[forecaster/forecaster.py]
    M --> API[api.py — FastAPI /optimize]
    FC --> API
    end

    API --> P1["/predict — latency_sec, energy_Wh"]
    API --> P2["/forecast/{region} — next-24h gCO2/kWh"]
    API --> P3["/greenest-hour/{region} — cheapest hour"]
    API --> P4["/current-carbon/{region} — latest intensity"]
```

## 2. Files

| File | Purpose | Key functions / classes |
|------|---------|-------------------------|
| `src/optimization_layer/api.py` | FastAPI app exposing predictor + forecaster as HTTP endpoints | `health`, `forecast_endpoint`, `greenest_hour_endpoint`, `current_carbon_endpoint`, `train_predictor`, `predict`, helper `_build_predict_row` |
| `src/optimization_layer/predictor/features.py` | Builds feature frames for the latency/energy predictor | `load_events`, `compute_tokens_out_avg`, `split_by_time`, `build_feature_frame`, `prepare` |
| `src/optimization_layer/predictor/predictor.py` | Trains and saves latency + energy models | `train`, `predict` |
| `src/optimization_layer/forecaster/forecaster.py` | Trains and runs the carbon-intensity forecaster | `load_carbon`, `build_frame`, `split_by_time`, `forecast`, `greenest_hour`, `_train`, `_feature_row` |
| `src/optimization_layer/predictor/test_predictor.py` | Tests for the predictor package | `test_no_leaked_columns`, `test_time_split_no_overlap`, `test_tokens_out_avg_fallback`, `test_predict_returns_two_columns` |
| `src/optimization_layer/forecaster/test_forecaster.py` | Tests for the forecaster | `test_forecast_returns_hours_rows`, `test_greenest_hour_is_min_of_forecast`, `test_time_split_no_overlap`, `test_build_frame_no_leakage` |
| `src/optimization_layer/models/predictor.joblib` | Saved predictor artifact (trained by `/train-predictor`) | — |
| `src/optimization_layer/README.md` | Existing Layer 3 readme (kept as-is) | — |
| `src/optimization_layer/__init__.py`, `predictor/__init__.py`, `forecaster/__init__.py` | Empty package markers | — |

Unused / uncertain items:
- `src/optimization_layer/models/predictor.joblib` exists locally but is **gitignored** (`src/optimization_layer/models/` and `*.joblib` in `.gitignore`), so it is not committed and must be trained locally before use.
- `lightgbm>=4.7.0` is in `pyproject.toml`/`requirements.txt` as an optional extra but is **not imported anywhere in Layer 3**.
- `prompts.csv` (event text) exists but is **not read by any Layer 3 file**; prompt text is not part of the features.

## 3. Data

### Sources

| Source | Rows | What it holds | Real or synthetic |
|--------|------|---------------|-------------------|
| `Synthetic_Data_Generator/out_full/events.csv` | 50,000 data rows (50,001 incl. header) | Inference events matching Layer 1 schema | Synthetic (`use_case` prefixed `syn_`) |
| `Synthetic_Data_Generator/out_full/carbon_series.csv` | 10,800 data rows | Hourly carbon intensity per region | Synthetic (daily cosine cycle, weekend dip, AR(1) noise, spikes) |
| `Synthetic_Data_Generator/out_full/prompts.csv` | 50,000 data rows | Prompt text per event (not used by Layer 3) | Synthetic |
| `ecogen.db` | — | Real events written by Layer 1 | Real — **not read by Layer 3** |

`events.csv` spans `2026-09-14` to `2026-12-12`. Regions: Germany, India, Norway, UK, US-West. Models: gemini-2.0-flash, llama3.1:8b, llama3.2:3b, mistral:7b, mixtral:8x7b. Task types: chat, code, extraction, reasoning, summarization, translation. GPU models: A100, H100, RTX4090, T4. Departments: Engineering, Legal, Marketing, Research, Support. Providers: gemini, ollama.

`carbon_series.csv` spans the same 90 days at hourly frequency: 5 regions × 2160 hours = 10,800 rows. Carbon intensity range approx 12.18 to 4224.79 gCO2/kWh.

### Input features and targets (units)

**Predictor** (`src/optimization_layer/predictor/features.py`)

Features (all known before a run — no runtime or power used, to avoid leakage):
- `tokens_in` — count
- `tokens_out_avg` — count, training-data mean `tokens_out` per (`model_name`, `task_type`); falls back to global training mean for unseen pairs
- `param_count_b` — billions of parameters
- `active_param_count_b` — billions of active parameters
- `num_gpus_used` — count
- `batch_size` — count
- One-hot dummies (drop_first=True): `model_name` (prefix `model`), `task_type` (prefix `task`), `gpu_model` (prefix `gpu`), `region` (prefix `region`)

Targets:
- `y_latency` = `runtime_sec` (seconds)
- `y_energy` = `power_draw_watts × runtime_sec × pue × num_gpus / 3_600_000 kWh`, then × 1000 = **Wh** (Layer 2 Tier 1 formula reused, not re-derived)

`runtime_sec`, `power_draw_watts`, `tokens_out` are **not** input features (would leak information known only after the run).

**Carbon forecaster** (`src/optimization_layer/forecaster/forecaster.py`)

Features per (`region`, `timestamp`):
- `hour` (0–23)
- `day_of_week` (0–6)
- `value_24h_ago` — carbon intensity 24 hours earlier (same hour yesterday)
- `mean_24h` — mean of the previous 24 values, computed from values strictly before the target time
- One-hot dummies for `region`

Target: `carbon_intensity_gco2_per_kwh` at that timestamp.

### Cleaning

- `load_events`: parses `timestamp` as UTC, drops rows missing any of `runtime_sec, power_draw_watts, tokens_in, timestamp, pue, num_gpus_used`.
- `build_frame` (forecaster): drops rows where `value_24h_ago`, `mean_24h`, or `target` is NaN (the first 24 hours of each region have no 24h-ago value).

### Train/test split

Both use **time-based splits only**, never random:
- `predictor/features.split_by_time`: sorts by `timestamp`, last 20% = test, earlier 80% = train.
- `forecaster.split_by_time`: same, `TEST_FRACTION = 0.2`.

Predictor test set: 9,954 rows. Forecaster test set: 2,136 rows.

## 4. Models

### Latency/energy predictor — ML

`src/optimization_layer/predictor/predictor.py::train`

- **Algorithm**: compares `LinearRegression` vs `RandomForestRegressor(n_estimators=100, random_state=42)`, separately for latency and energy. Picks the better **family** by mean MAE across the two targets; ties go to neither explicitly (whichever has lower mean MAE).
- **Why it suits the task**: regression on tabular event features; RandomForest handles non-linear/categorical interactions without scaling; LinearRegression is the simple baseline.
- **Inputs**: `X_train, X_test` (numeric features + one-hot dummies), `y_lat_train/test`, `y_en_train/test` (seconds, Wh).
- **Outputs**: saved joblib payload with `latency_model`, `energy_model`, `family` (+ metadata added by `api.py`: `x_columns`, `tokens_out_avg_map`, `tokens_out_global_mean`, `numeric_cols`, `region_cols`).
- **Metrics (read-only evaluation on the synthetic time-based test split, saved family = random_forest)**:
  - latency: MAE 3.7609 s, R² 0.1666
  - energy: MAE 0.194 Wh, R² 0.1223
- **Baseline**: LinearRegression (the other family compared against).
- **Saved model file**: `src/optimization_layer/models/predictor.joblib` — gitignored, not committed. Trained on demand via `POST /train-predictor`.
- Saved artifact currently on disk: family `random_forest`, 22 feature columns, `tokens_out_global_mean` ≈ 364.19.

### Carbon forecaster — ML with rule-based baseline

`src/optimization_layer/forecaster/forecaster.py::_train`

- **Algorithm**: compares "same hour yesterday" baseline (uses `value_24h_ago` directly) vs `RandomForestRegressor(n_estimators=100, random_state=42)`. Keeps the better by test MAE; baseline wins ties (for simplicity).
- **Why it suits the task**: carbon intensity is strongly daily/weekly cyclical, so "same hour yesterday" is a strong, interpretable baseline; RandomForest captures residual patterns.
- **Inputs**: hourly carbon series per region.
- **Outputs**: forecast of next `hours` timestamps with predicted `gCO2/kWh`; `greenest_hour` returns the minimum forecast hour.
- **Metrics (read-only evaluation on synthetic time-based test split)**:
  - baseline (same hour yesterday): MAE 74.11 gCO2/kWh
  - random forest: MAE 58.95 gCO2/kWh → **random forest kept**
- **Baseline**: same hour yesterday.
- **Forecasting is recursive**: each hour's prediction is fed into the next hour's 24h window (`window = window[1:] + [pred]`), so errors can accumulate across the 24-hour horizon.

### Routing / recommendation engine

**Not present.** There is no routing component and no recommendation engine in the code. The CLAUDE.md planned layout mentions `router/` and `optimizer/` directories, but they do not exist. Only `predictor/` and `forecaster/` are implemented. Any "recommendation" is limited to `greenest_hour` returning the lowest-carbon forecast hour.

## 5. Tech stack

| Library | Version (requirements.txt) | Where used in Layer 3 |
|---------|---------------------------|----------------------|
| fastapi | 0.141.1 | `api.py` — web app, request/response schemas |
| uvicorn | 0.53.0 | serving the API (`uvicorn src.optimization_layer.api:app`) |
| pydantic | 2.13.5 | `api.py` — `BaseModel` request/response classes |
| joblib | 1.6.0 | `predictor.py`, `api.py` — save/load model artifacts |
| pandas | 3.1.2 | all Layer 3 files — data frames, CSV I/O, dummies |
| numpy | 2.5.5 | transitive (pandas/scikit-learn); not imported directly in Layer 3 |
| scikit-learn | 1.10.0 | `predictor.py` (LinearRegression, RandomForestRegressor, MAE, R²); `forecaster.py` (RandomForestRegressor, MAE) |
| python-dotenv | 1.2.3 | `main.py` (root app), not Layer 3 itself |
| sqlalchemy | 2.0.54 | Layers 1/2 only (not Layer 3) |

Optional extras listed but unused in Layer 3: `lightgbm>=4.7.0`. Per CLAUDE.md, optional extras need a fallback — none is needed here because nothing imports them.

Tests run with `pytest 9.2.0` under Python 3.14.10 in `.venv`. All 8 Layer 3 tests pass.

## 6. Worked example

Trace event row 1 of `events.csv` through the **predictor**:

Raw row: `gemini-2.0-flash`, `code`, `tokens_in=91`, `tokens_out=425`, `runtime_sec=2.6305`, `power_draw_watts=253.02`, `pue=1.1`, `num_gpus_used=1`, `param_count_b=30`, `active_param_count_b=30`, `gpu_model=RTX4090`, `batch_size=1`, `region=US-West`.

1. `tokens_out_avg` for (`gemini-2.0-flash`, `code`) from training data = **356.59** (the real `tokens_out=425` is not used as input).
2. Energy target (Layer 2 Tier 1 formula): `253.02 × 2.6305 × 1.1 × 1 / 3600 = 0.2034 kWh → 203.4 Wh`... 

Wait — recompute carefully: `253.02 × 2.6305 × 1.1 × 1 / 3_600_000 = 0.0002034 kWh`, × 1000 = **0.2034 Wh**. (The formula divides by 3.6e6 to get kWh, then multiplies by 1000 for Wh.)

3. Energy target for reference (Layer 2 Tier 1 formula): `253.02 × 2.6305 × 1.1 × 1 / 3_600_000 = 0.0002034 kWh`, × 1000 = **0.2034 Wh**.
4. Features assembled: numeric `[91, 356.59, 30, 30, 1, 1]` + one-hot dummies for model/task/gpu/region aligned to the 22 training columns.
5. Saved model (family `random_forest`) predicts `latency_sec` and `energy_Wh` for this row.
6. `POST /predict` returns `{latency_sec, energy_Wh, model_family: "random_forest"}`.

Actual predicted numbers depend on the trained artifact (not retrained here); the important point is that inputs are pre-run-known values only.

## 7. Weaknesses

- **Synthetic data only**: both datasets are generated by `Synthetic_Data_Generator`. Metrics (MAE/R² above) are optimistic until validated on real events from `ecogen.db`. CLADE.md requires every report to state this.
- **Low explanatory power**: predictor R² is low (latency 0.1666, energy 0.1223) on synthetic data — the features explain little variance; likely underfitting or weak signal, not necessarily a bug.
- **Hardcoded paths**: `DEFAULT_EVENTS_CSV` and `DEFAULT_CARBON_CSV` point at `Synthetic_Data_Generator /out_full/` (note the trailing space in the directory name). If that file moves, endpoints break with 404.
- **No real-data path**: Layer 3 never reads `ecogen.db`, so it cannot be evaluated on or retrained from real events without code changes.
- **Recursive forecast error accumulation**: the 24-hour carbon forecast feeds each prediction back into the rolling window, so errors compound over the horizon.
- **Region dummies limited to training regions**: a forecast for a region not seen in training gets all-zero region dummies (silently degrades).
- **Model artifact not committed**: `predictor.joblib` is gitignored; a fresh checkout must run `POST /train-predictor` before `/predict` works (API returns 404 with a clear message until then).
- **Tie handling**: forecaster keeps baseline on ties; predictor's family choice has no explicit tie rule beyond `min`.
- **Fixed seed**: `random_state=42` — good for reproducibility, but a single seed only.
- **Unused optional dependency**: `lightgbm` is listed but unused.

## 8. Viva — 10 likely guide questions

**Q1. What does Layer 3 do?**
A: Predicts inference latency + energy (predictor) and forecasts 24-hour regional carbon intensity (carbon forecaster), exposed via FastAPI at `/optimize`.

**Q2. How does Layer 3 connect to Layers 1 and 2?**
A: Layer 1 writes events to `ecogen.db`; Layer 2 computes energy/carbon from those events; Layer 3 reads synthetic CSVs (not `ecogen.db`) and predicts/forecasts. It is read-only and on-demand; Layer 1 is unchanged.

**Q3. Is the train/test split random?**
A: No. Both modules use a time-based split: older rows train, newer rows test (80/20), never shuffled.

**Q4. Is future data used in training?**
A: No. `tokens_out` is replaced by a training-only average; `runtime_sec`/`power_draw_watts` are never inputs. The forecaster's `value_24h_ago` and `mean_24h` use only values strictly before the target time.

**Q5. Which model is used for the predictor?**
A: Whichever of LinearRegression or RandomForestRegressor has lower mean MAE on the test split. Saved artifact on disk: RandomForestRegressor for both latency and energy.

**Q6. Which model is used for the carbon forecaster?**
A: Whichever of "same hour yesterday" (baseline) or RandomForestRegressor has lower test MAE; baseline wins ties. On the synthetic test split, random forest won (MAE 58.95 vs 74.11).

**Q7. Are model artifacts committed?**
A: No. `src/optimization_layer/models/*.joblib` is gitignored; train once locally via `POST /train-predictor`.

**Q8. Is the data real?**
A: No. `events.csv` and `carbon_series.csv` are synthetic; metrics are optimistic until validated on real data.

**Q9. What is the energy formula?**
A: Layer 2 Tier 1, reused: `energy_kWh = power_draw_watts × runtime_sec × pue × num_gpus / 3_600_000`, then × 1000 to get Wh.

**Q10. Is there a routing or recommendation engine?**
A: No routing/recommendation component exists in the code. The only "recommendation" is `greenest_hour`, which returns the forecast hour with the lowest predicted carbon intensity.
