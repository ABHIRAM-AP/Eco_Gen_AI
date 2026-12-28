# Layer 3 — Optimization (Carbon Forecaster + Predictor API)

Predicts hourly gCO2/kWh for the next 24 hours per region (carbon forecaster) and predicts
inference latency + energy per event (energy/latency predictor). Exposed as a standalone
FastAPI API in `src/optimization_layer/api.py`.

## Data
Carbon intensity comes from `Synthetic_Data_Generator/out_full/carbon_series.csv`, produced by
`Synthetic_Data_Generator/carbon.py`. Columns: `timestamp` (UTC, hourly), `region`,
`carbon_intensity_gco2_per_kwh`. Five regions: UK, India, Germany, US-West, Norway.
90 days of hourly history (2026-09-14 to 2026-12-12). The data is synthetic and has a daily
cosine cycle (evening peak), a weekend dip, and AR(1) noise with occasional spikes — suitable
for forecasting. Metrics are optimistic until validated on real data.

Predictor trains on `Synthetic_Data_Generator/out_full/events.csv` (the synthetic events
schema written by Layer 1).

## Flow

### Carbon forecaster
1. `load_carbon` reads the series and parses UTC timestamps.
2. `build_frame` builds features with no future data leakage: region, hour, day of week,
   `value_24h_ago` (same hour yesterday), and `mean_24h` (mean of the previous 24 values,
   computed from values strictly before the target time).
3. `split_by_time` splits older rows to train and newer rows to test — never random.
4. `_train` fits a baseline (same hour yesterday) and a `RandomForestRegressor`, compares
   MAE on the test set, and keeps the better model.
5. `forecast(region)` predicts the next 24 hours recursively using only known/predicted
   past values (no future data).
6. `greenest_hour(region)` returns the forecast hour with the lowest predicted intensity.

### Predictor
7. `train-predictor` fits LinearRegression vs RandomForestRegressor for latency and energy,
   keeps the better family by MAE on a time-based split, and saves it to
   `src/optimization_layer/models/predictor.joblib` (gitignored, not committed).
8. `predict` loads the saved model and predicts `latency_sec` + `energy_Wh` for a
   hypothetical event (model, task type, tokens, GPU, region, etc.).

## API endpoints (`uvicorn src.optimization_layer.api:app --port 8003`)

| Method | Path | What it does |
|--------|------|--------------|
| GET | `/health` | Layer 3 health + capability summary |
| GET | `/forecast/{region}?hours=24` | Next-N hourly gCO2/kWh forecast per region |
| GET | `/greenest-hour/{region}?hours=24` | Forecast hour with the lowest predicted intensity |
| GET | `/current-carbon/{region}` | Latest available carbon intensity for a region |
| POST | `/train-predictor` | Train + save the latency/energy predictor joblib |
| POST | `/predict` | Predict `latency_sec` + `energy_Wh` for a hypothetical event |

## Functions
- `forecast(region, hours=24, carbon_path=...)` → DataFrame of `timestamp` and
  `predicted_carbon_intensity_gco2_per_kwh` for the next `hours` hours.
- `greenest_hour(region, hours=24, carbon_path=...)` → dict with the cheapest (greenest)
  forecast hour timestamp and its predicted intensity.
- `train_predictor(events_csv_path, model_path)` → saves the better of LR/RF to joblib.
- `predict(req)` → `latency_sec`, `energy_Wh`, `model_family`.

## Results
Run the test suite to see baseline vs random forest MAE and which model is kept.
Results are computed on synthetic data and are optimistic until validated on real data.

## Guide questions
**Q: Is future data used?**
A: No. `value_24h_ago` and `mean_24h` are computed from values strictly before the target
timestamp, and forecasts build a rolling window updated only with past or predicted values.

**Q: Which model is used?**
A: Whichever of "same hour yesterday" (baseline) or random forest has lower test MAE; ties
go to the simpler baseline.

**Q: Is the split random?**
A: No. It is strictly time-based: older rows train, newer rows test.

**Q: Is the data real?**
A: No. It is synthetically generated; state in any report that metrics are optimistic until
validated on real data.

**Q: Are model artifacts committed?**
A: No. `src/optimization_layer/models/*.joblib` is gitignored; train it once with
`POST /train-predictor` and the artifact stays local.

**Q: Does Layer 3 run automatically on new events?**
A: No. Layer 3 is a separate service you call on demand. Layer 1 (`/ingest/event`) is
unchanged — new events write to ecogen.db and are not automatically routed through Layer 3.
