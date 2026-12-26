# PLAN.md — Layer 3 Optimization Layer (EcoGen-AI)

Status: awaiting approval (Step 1 of workflow)

## Conflicts resolved (repo wins)

- `Synthetic_Data_Generator` directory has a trailing space in its name; Layer 3 reads it as a data source, never modifies it.
- `out_full/` exists locally (~50k events, 90 days, 5 regions: UK, India, Germany, US-West, Norway) and its columns match the real events table exactly. `out/` is a smoke-test subset.
- Existing Layer 1/2, policy and dashboard code in `src/` is read-only for this work. New code goes only in `src/optimization_layer/`.
- `.gitignore` already ignores `src/optimization_layer/models/` and `src/optimization_layer/reports/`; will also add `*.joblib` and `ecogen.db.bak`.
- No root files added. `.gitignore` already ignores `test_*.csv`.

## Proposed layout

```
src/optimization_layer/
  __init__.py
  config.py            # paths, seeds, constants, optional-dependency flags
  common/
    __init__.py
    paths.py           # repo-root-relative path helpers (no absolute paths)
    data.py            # load events/prompts/carbon_series from CSV (gitignored data dir)
    splits.py          # time-based train/val/test split (no random splits)
  classifier/
    __init__.py, model.py, train.py, evaluate.py, infer.py, test_classifier.py
  predictor/
    __init__.py, model.py, train.py, evaluate.py, infer.py, test_predictor.py
  forecaster/
    __init__.py, model.py, train.py, evaluate.py, infer.py, test_forecaster.py
  cache/
    __init__.py, store.py, embed.py, test_cache.py
  router/
    __init__.py, route.py, policy.py, evaluate.py, test_router.py
  optimizer/
    __init__.py, prompt.py, test_optimizer.py
  models/              # *.joblib artifacts (gitignored)
  reports/             # report.md + PNGs (gitignored)
  tests/               # only if repo convention prefers; here per-module tests live beside modules
  train_all.py
  evaluate_all.py
  demo_route.py
  README.md
  PLAN.md
```

Import style follows `src/policy_filter`: relative imports within the package (`from ..common.paths import ...`), module docstrings, type hints, short docstrings, no comments beyond non-obvious WHY.

## Components (in order, each paused for review + commit)

1. **common** — paths, data loading, time-based split, seed, optional-dep availability flags.
2. **classifier** — prompt text (+ task_type) -> simple|medium|complex. Baseline: TF-IDF + logistic regression. Final: GradientBoosting on TF-IDF + length features (LightGBM if installable, else HistGradientBoosting). Metrics: accuracy, macro-F1, confusion matrix, baseline vs final.
3. **predictor** -> runtime_sec and energy_kwh. Energy = Layer 2 Tier 1 formula: `(power_draw_watts x pue x runtime_sec / 3.6e6)` (reused, not re-derived). Baseline linear; final gradient boosting. Metrics: MAE, MAPE, R2, feature importances, prediction intervals.
4. **forecaster** — hourly carbon_intensity per region, 24h/48h horizons. Baselines: persistence and seasonal-naive. Model: gradient boosting with lag/hour/day/region features. Rolling-origin eval, MAE/MAPE per region vs baselines. Honest if it doesn't beat seasonal-naive.
5. **cache** — embed prompts (sentence-transformers if installable, else TF-IDF cosine fallback), vector index (FAISS if installable, else numpy), get/put with TTL + size limit, threshold tuned against cluster_id/is_duplicate_of ground truth; report precision/recall/hit-rate vs threshold + estimated savings.
6. **router** — route(request): policy -> cache check -> classify complexity -> enumerate (model, region) -> predict energy/latency -> forecasted carbon -> gCO2e and cost per option -> lowest-carbon option within latency/cost/quality constraints -> decision + explanation + alternatives + estimated savings vs default. Policy exclusions never chosen; complex prompts never below min model size. Tested with two policies.
7. **optimizer** — small rule-based prompt optimizer: trim whitespace/boilerplate, shorter-equivalent suggestions, estimate token/energy/carbon saved via predictor.
8. **tests** — data loading, no time-split leakage, each model beats baseline (or logs warning), route() respects two policies, cache hit/miss.
9. **train_all.py** — trains everything.
10. **evaluate_all.py** — writes `reports/report.md` with metric tables + PNG charts (confusion matrix, predicted vs actual, forecast vs actual per region, cache threshold curve, router savings).
11. **demo_route.py** — 5 sample prompts through route(), prints decision, alternatives, carbon/cost saved vs default.
12. **README.md** — plain-language explanation, Mermaid data-flow diagram, how to run train/evaluate/demo, 5-minute demo script, honesty statement (synthetic data -> optimistic metrics), "How to retrain on real data" and "How to regenerate training data" sections.

## Optional hook (off by default)

One thin function in the existing code path calling `optimization_layer.router.route()` behind a feature flag defaulting to OFF. Layers 1/2 unchanged unless enabled. Location and exact hook to be proposed after router review (not modifying protected code unless approved).

## Proposed /route endpoint

Add a `/route` FastAPI route (new file under `src/`, e.g. a small router module) that accepts `{prompt, department, candidate_regions, company_id}` and returns the router decision. Mounted alongside `/ingest` and `/analytics`. Only added after core Layer 3 is reviewed; does not touch existing apps.

## Dashboard proposal (not implemented)

Surface router decisions + estimated savings in the existing `static/` dashboard: a "Routing" panel showing last decision, chosen model/region, estimated gCO2e/cost saved vs default, and a savings trend chart fed from a new `/analytics/router-savings` endpoint (read-only logging of route() decisions to a separate table, not ecogen.db).

## Training data

`Synthetic_Data_Generator/out_full/{events.csv, prompts.csv, carbon_series.csv}` — verified present (~50k rows). Use `out/` only for smoke tests.

## Honesty

Every README/report states metrics are optimistic until validated on real data; models learn the simulator's rules.