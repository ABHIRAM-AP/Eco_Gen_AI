# EcoGen-AI

Tracks and reduces the energy/carbon footprint of AI usage.
- Layer 1: event tracking into ecogen.db (events table)
- Layer 2: audit and energy/carbon/cost formulas
- Policy layer: per-company JSON profiles in policies/ (code in src/policy_filter/)
- Dashboard: static/
- Optimization layer (Layer 3, in progress): ML layer in src/optimization_layer/ (complexity classifier, energy/latency predictor, carbon forecaster, semantic cache, router, prompt optimizer)
- Synthetic_Data_Generator/: offline generator for Layer 3 training data (out_full/ = full run, out/ = smoke tests)

## Protected (do not edit unless I say so)
- Existing Layer 1/2, policy and dashboard code in src/ (read it, reuse it, don't change it)
- policies/, Synthetic_Data_Generator/, static/
- ecogen.db: never write to it. Use a copy for tests.
- .env: never read or print it.
- New Layer 3 code goes in src/optimization_layer/ only.

## Rules
- Real events are evaluation-only. Never train on them.
- Models are trained on synthetic data. Every README and report must say metrics are optimistic until validated on real data.
- Reuse Layer 2 formulas (energy = power_draw_watts x pue x runtime_sec / 3.6e6) instead of re-deriving them. If the repo differs, follow the repo and tell me.
- Time series and anything time-dependent: time-based splits, never random.
- Fixed seeds. No absolute paths. Must run locally and in Google Colab.
- Only add root files when asked. Put new code in src/optimization_layer/.
- Follow the existing src/ package style, imports and test location.
- Dependencies: use `uv add`, keep requirements.txt in sync. Prefer scikit-learn/pandas/numpy; optional extras (LightGBM, FAISS, sentence-transformers) need a fallback.
- Model artifacts (*.joblib), reports and large CSVs must not be committed.

## Optimization layer layout (planned)
src/optimization_layer/{common,classifier,predictor,forecaster,cache,router,optimizer}/, plus models/, reports/, tests/, config.py, train_all.py, evaluate_all.py, README.md, PLAN.md

## Events table columns
id, model_name, task_type, tokens_in, tokens_out, runtime_sec, power_draw_watts, carbon_intensity, region, timestamp, provider, pue, gpu_model, num_gpus_used, batch_size, cost_usd, department, use_case, param_count_b, active_param_count_b
Synthetic rows have use_case prefixed "syn_". Prompt text is not in this table; it lives in prompts.csv (event_id, prompt, complexity, cluster_id, is_duplicate_of).

## Working style
- Plan first for any multi-file change. Show the plan, wait for approval.
- Build one component at a time: implement, test, report metrics, stop for review.
- Type hints, short docstrings, a pytest file per module.
- Keep replies short. Don't re-print files you just wrote; summarize what changed.
- When unsure, mark it "unverified" instead of guessing.

## Commands
- Tests: uv run pytest
- Generator: see Synthetic_Data_Generator/README.md for the exact run command
- Layer 3 train/evaluate commands: not created yet. Add them here after Layer 3 is built (planned: src/optimization_layer/train_all.py, src/optimization_layer/evaluate_all.py)