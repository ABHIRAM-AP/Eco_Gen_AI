# Phase 2, Section 6 — Optimization Layer Architecture

## A. Complexity Classifier

### Input Features
- `prompt` (text): TF-IDF features (max 5000, ngram 1-2).
- `task_type` (categorical): OneHotEncoder.
- `prompt` length: character count and word count (LengthFeatures).

### Feature Extraction
- `TfidfVectorizer` on prompt text (`classifier/model.py:42`).
- `OneHotEncoder` on task_type (`classifier/model.py:47`).
- `LengthFeatures` custom transformer (chars, words) (`classifier/model.py:64-76`).

### Baseline Model
- `LogisticRegression(max_iter=2000, random_state=SEED)` (`classifier/model.py:86`).

### Final Model
- `LGBMClassifier` (if HAS_LIGHTGBM) or `HistGradientBoostingClassifier` fallback (`classifier/model.py:119-135`).

### Training
- `train_classifier(events, prompts)` in `classifier/train.py`.
- Joins events with prompts on `event_id`.
- Time-based split: `split_events_by_time()`.

### Evaluation
- Accuracy, macro-F1, confusion matrix in `classifier/evaluate.py`.

### Inference
- `load_final()` in `classifier/infer.py` loads `classifier_final.joblib`.
- `classify()` single-prompt prediction, `classify_batch()` DataFrame classification.

### Saved Artifacts
- `classifier_baseline.joblib`, `classifier_final.joblib`, `classifier_metadata.json`.

---

## B. Energy/Latency Predictor

### Input Features
- `model_name`, `gpu_model`, `num_gpus_used`, `batch_size`, `tokens_in`, `tokens_out`, `region`, `timestamp` (hour-of-day).

### Targets
- `runtime_sec`, `energy_kwh`.

### Energy Formula Reuse
- Energy target computed via `add_energy_kwh()` from `common.data`:
  `energy_kwh = (power_draw_watts × pue × runtime_sec × num_gpus) / 3.6e6`
- This reuses Layer 2 Tier 1 formula, not re-derived.

### Baseline Model
- `LinearRegression()`.

### Final Model
- `LGBMRegressor` (if HAS_LIGHTGBM and final=True) or `LinearRegression()` fallback.

### Training
- `train_predictor(events)` in `predictor/train.py`.
- Time-based split: `split_events_by_time()`.
- One model per target.

### Evaluation
- MAE, MAPE, R² per target in `predictor/evaluate.py`.
- Feature importances (for tree models).

### Inference
- `load_predictor()` in `predictor/infer.py`.
- `predict(X)` returns DataFrame with both targets.
- `predict(model_name, gpu_model, ..., timestamp)` single-configuration prediction.

### Saved Artifacts
- `predictor_runtime_sec.joblib`, `predictor_energy_kwh.joblib`, `predictor_metadata.json`.

---

## C. Carbon Forecaster

### Carbon Intensity Data
- `carbon_series.csv`: timestamp, region, carbon_intensity_gco2_per_kwh.
- Loaded from `Synthetic_Data_Generator/out_full/`.

### Lag Features
- Historical carbon intensity lags: 1h, 3h, 6h, 24h, 48h, 168h (`forecaster/model.py:LAG_HOURS`).

### Temporal Features
- Hour-of-day, day-of-week, is_weekend.

### Region Encoding
- Region one-hot encoding (5 regions: UK, India, Germany, US-West, Norway).

### Per-Region Models
- One model per horizon (24h, 48h) — not per region.

### Forecast Horizons
- 24h and 48h ahead.

### Evaluation
- MAE and MAPE per region vs baselines (persistence, seasonal-naive).
- Rolling-origin evaluation (last 20% of time per region).
- Honest reporting if model does not beat seasonal-naive.

### Inference
- `load_forecaster()` in `forecaster/infer.py`.
- `forecast(carbon, region, horizon, as_of)` returns single gCO2/kWh value.
- `CarbonForecaster.predict(carbon, horizon, as_of)` returns Series indexed by region.

### Saved Artifacts
- `forecaster_24h.joblib`, `forecaster_48h.joblib`, `forecaster_metadata.json`.

---

## D. Router

### RouteRequest
- `prompt`, `department`, `candidate_regions`, `company_id`, `tokens_in`, `tokens_out`, `task_type`, `timestamp`.

### Policy Loading
- `load_routing_policy(company_id)` from `src/optimization_layer/router/policy.py`.

### Complexity Classification
- Classifier predicts `simple | medium | complex`.

### Candidate Generation
- Eligible models: filtered by `policy.model_allowed()`.
- Eligible regions: filtered by `policy.region_allowed()`.
- Complex prompts: models below `policy.min_params_b_complex` excluded.

### Runtime and Energy Prediction
- Predictor infers `runtime_sec` and `energy_kwh` per candidate.

### Carbon Forecasting
- Forecaster forecasts carbon intensity for candidate's region.

### Cost Estimation
- `_estimate_cost()` in `route.py`:
  - Gemini: per-token pricing ($0.10 in, $0.40 out per 1M).
  - Ollama: GPU-hour pricing by model size.

### Quality Constraints
- `max_latency_sec`, `max_cost_usd`, `max_carbon_gco2eq` from policy.
- Candidates exceeding limits marked ineligible.

### Candidate Selection
- Lowest-carbon eligible option selected.
- Tie-break: cost, then runtime.

### RouteDecision
- `chosen`: selected Option.
- `alternatives`: top 3 eligible non-chosen options.
- `complexity`: predicted complexity.
- `policy_name`: policy name.
- `explanation`: human-readable summary.
- `savings_vs_default`: carbon/cost/energy saved vs default model/region.
- `cache_hit`: (always False currently).

---

## E. Training Orchestration

### `train_all.py`
- Loads events, prompts, carbon from `out_full/`.
- Trains classifier → predictor → forecaster in sequence.
- Saves model artifacts to `models/`.
- Writes `train_all_summary.json` and `train_all_report.txt`.

### `evaluate_all.py`
- Loads test data (time-based split).
- Evaluates classifier, predictor, forecaster.
- Generates PNG plots and `report.md`.

### Dependencies Between Submodules
- Router depends on: classifier, predictor, forecaster (via `infer.py`).
- Predictor depends on: `common.data` (for energy formula).
- All depend on: `common.splits` (time-based splits), `config.py` (paths, seeds).

---

## F. Relationship to Rest of EcoGen-AI

- **STATICALLY VERIFIED**: The Optimization Layer is standalone. It does not access `ecogen.db`, does not mount as FastAPI app, and is not imported by `main.py`.
- **STATICALLY VERIFIED**: The router imports `load_routing_policy` from `src/optimization_layer/router/policy.py`, which is separate from `src/policy_filter/policy.py` (the main policy filter). These are different policy implementations.
- **UNVERIFIED**: Whether the router's `policy.py` is functionally equivalent to or divergent from the main policy filter.
