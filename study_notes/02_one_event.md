# Phase 2 — One Event, End to End

**Audience:** someone starting from zero, explaining to a project guide. Builds on Phase 1; does not repeat it.

---

## 1. How this row was picked

I did not regenerate anything. The existing `out_full/` folder already holds a fixed-seed run (seed 42, 50,000 events, 90 days). I read its CSVs and took the **first event (id = 1)**. All values below are real values from those files.

## 2. The three matching rows

**events.csv — row id=1:**
`id=1, model_name=gemini-2.0-flash, task_type=code, tokens_in=91, tokens_out=425, runtime_sec=2.6305, power_draw_watts=253.02, carbon_intensity=281.42, region=US-West, timestamp=2026-09-14 00:00:20.898925707+00:00, provider=gemini, pue=1.1, gpu_model=RTX4090, num_gpus_used=1, batch_size=1, cost_usd=0.000179, department=Marketing, use_case=syn_chatbot, param_count_b=30.0, active_param_count_b=30.0`

**prompts.csv — row event_id=1:**
`event_id=1, prompt="Write a Rust function that read a file with pr...", complexity=medium, cluster_id=35662, is_duplicate_of=NaN (not a duplicate)`

**carbon_series.csv — matching hour:**
`timestamp=2026-09-14 00:00:00+00:00, region=US-West, carbon_intensity_gco2_per_kwh=281.42` (matches the event's carbon_intensity exactly).

## 3. Every column: meaning, unit, value here, creator

| Column | Meaning | Unit | Value here | Created by |
|---|---|---|---|---|
| id | Event number | none | 1 | `traffic.generate_timestamps` (1-indexed) |
| model_name | Which LLM ran | name | gemini-2.0-flash | `traffic.assign_model_and_gpu` (department-weighted choice) |
| task_type | Kind of request | category | code | `simulator.simulate_event` (random choice; not verified it uses prompt) |
| tokens_in | Input size | tokens | 91 | `simulator.simulate_event` (lognormal by complexity) |
| tokens_out | Output size | tokens | 425 | `simulator.simulate_event` (lognormal by complexity) |
| runtime_sec | How long it took | seconds | 2.6305 | `simulator.simulate_event` (ttft + tokens_out/throughput × noise) |
| power_draw_watts | GPU power while running | watts | 253.02 | `simulator.simulate_event` (gpu load × utilization × num_gpus) |
| carbon_intensity | Grid carbon at that hour | gCO2/kWh | 281.42 | `carbon.get_carbon_at_timestamp` (from carbon series) |
| region | Where it ran | name | US-West | `traffic.assign_model_and_gpu` (uniform random) |
| timestamp | When it happened | UTC datetime | 2026-09-14 00:00:20.9 | `traffic.generate_timestamps` (Poisson over hour weights) |
| provider | Who hosts the model | name | gemini | `simulator.simulate_event` (from model config) |
| pue | Data-center overhead | ratio | 1.1 | `traffic.assign_model_and_gpu` (from region config) |
| gpu_model | GPU used | name | RTX4090 | `traffic.assign_model_and_gpu` (by model size) |
| num_gpus_used | GPUs used | count | 1 | `traffic.assign_model_and_gpu` |
| batch_size | Requests batched | count | 1 | `traffic.assign_model_and_gpu` (mostly 1) |
| cost_usd | Money spent | USD | 0.000179 | `simulator.simulate_event` (API pricing for gemini) |
| department | Who asked | name | Marketing | `traffic.generate_timestamps` (department profile) |
| use_case | Synthetic label | name | syn_chatbot | `simulator.simulate_event` (random syn_ label) |
| param_count_b | Model size | billion params | 30.0 | `simulator.simulate_event` (from model config) |
| active_param_count_b | Active params | billion params | 30.0 | `simulator.simulate_event` (from model config) |

## 4. The story in order (and dependencies)

1. **Time** — 2026-09-14 00:00:20.9 UTC. Depends on: department profile (Marketing has low weight at hour 0) + Poisson sampling. Marketing is an exception: most departments sleep at midnight; Marketing's weight at hour 0 is 0.05, so this event is a rare night-time one (not verified as typical).
2. **Department** — Marketing. Depends on: the traffic sampler splits events across 5 departments.
3. **Region** — US-West. Depends on: uniform random choice among 5 regions (not tied to department).
4. **Model** — gemini-2.0-flash (30B params). Depends on: department model probabilities (Marketing leans smaller; gemini still got 35% chance).
5. **GPU** — RTX4090. Depends on: model size (≤30B → RTX4090/A100 50/50; here RTX4090 chosen).
6. **Prompt** — "Write a Rust function that read a file with pr..." Depends on: task_type=code (medium template) + slot filling. Complexity=medium was sampled independently (50/35/15 simple/medium/complex).
7. **Tokens** — in=91, out=425. Depends on: complexity=medium (lognormal mean 5.5/5.8). Note: tokens_in is much smaller than the prompt's apparent length (not verified; the simulator sets tokens from complexity, not from actual prompt length).
8. **Runtime** — 2.63s. Depends on: tokens_out (425), model throughput (150 tps on T4), GPU speed (RTX4090 = 1.4×), batch penalty (1.0), plus lognormal noise (~0.15 sigma) and possibly a cold-start multiplier (1% chance, 5×).
9. **Power** — 253.02 W. Depends on: GPU load (RTX4090 = 380 W), utilization (medium model → 0.65–0.85), num_gpus (1).
10. **Cost** — $0.000179. Depends on: provider=gemini API pricing ($0.10/M in, $0.40/M out) × tokens.
11. **Carbon intensity** — 281.42 gCO2/kWh. Depends on: region=US-West base (250) × daily cycle × weekend factor × AR(1) noise × spikes. At hour 0 (midnight UTC) the cosine peak is at 19:00, so midnight is near a trough-ish value; 281 is close to base 250 (not verified precisely).
12. **Energy (not stored, but derivable)** — (power − idle) × runtime × pue × num_gpus / 3.6e6. Idle estimated at 15% of load watts.

## 5. Mermaid dependency diagram

```mermaid
flowchart TD
  Dept[Department] --> Time[timestamp]
  Dept --> Model[model_name]
  Model --> GPU[gpu_model]
  Model --> Params[param_count_b]
  Complexity[complexity] --> Tokens[tokens_in / tokens_out]
  Tokens --> Runtime[runtime_sec]
  GPU --> Runtime
  GPU --> Power[power_draw_watts]
  Model --> Power
  Region[region] --> Carbon[carbon_intensity]
  Region --> PUE[pue]
  Provider[provider] --> Cost[cost_usd]
  Tokens --> Cost
  Runtime --> Cost
  Power --> Energy[energy kWh derivable]
  Runtime --> Energy
  PUE --> Energy
```

## 6. Known before vs. only after the LLM call

**Known before the call (inputs):** model_name, task_type, region, department, gpu_model, pue, batch_size, num_gpus_used, param counts, prompt text, complexity. These are what a router/optimizer can use to *decide* routing.

**Only after the call (outcomes):** tokens_in/out (partially), runtime_sec, power_draw_watts, cost_usd, carbon_intensity (depends on hour). These are what you *predict*.

**Why it matters for training:** a predictor model must use only pre-call features to predict post-call outcomes. If you accidentally include post-call fields (like runtime) as inputs, you get data leakage and unrealistically good metrics. (Not verified which features the actual Layer 3 predictor uses — check src/optimization_layer/predictor.)

## 7. Anything unrealistic or inconsistent in this row

- tokens_in=91 for a medium-complexity code prompt that is visibly a full sentence ("Write a Rust function that read a file..."). The simulator derives tokens from complexity, not from the actual prompt text. So token counts are only loosely coupled to prompt length. (Verified in simulator.py lines 115-127.)
- task_type is sampled randomly in simulator.py and may not match the prompt's template task type (the prompt here is a code template, and task_type=code happens to match — not verified as always).
- use_case=syn_chatbot while task_type=code and department=Marketing: the use_case is sampled independently and is just a random syn_ label, so it need not align with task_type or department. (Verified in simulator.py line 211.)
- cost_usd for gemini uses only token counts, not runtime/GPU — fine for an API provider, but means cost and energy are on different bases for gemini vs ollama. (Verified.)
- power_draw_watts has ~0.5% chance of being None (missing value injection); this row is present. (Verified in simulator.py.)
- carbon_intensity exactly equals the carbon_series value for that hour — consistent. (Verified.)

## 8. Viva questions and answers

1. **How did you get tokens_in=91?** — The simulator draws tokens_in from a lognormal distribution whose mean depends on complexity (medium → ~245 mean); 91 is just one draw. It is not computed from the prompt text.
2. **Why is carbon_intensity 281.42?** — It is the carbon series value for US-West at 2026-09-14 00:00 UTC, which applies a daily cycle, weekend factor, AR(1) noise, and possible spikes on top of the base 250.
3. **Which fields are known before the LLM runs?** — model, region, GPU, department, prompt, complexity, and config. Runtime, power, cost come after.
4. **Why does that distinction matter?** — To avoid data leakage when training predictors; only pre-call features may be inputs.
5. **What creates cost for a gemini event?** — API token pricing: input tokens × $0.10/M + output tokens × $0.40/M.
6. **What creates runtime?** — ttft + tokens_out / effective_throughput, times lognormal noise (and 5× for ~1% cold starts).
7. **Is this row a duplicate prompt?** — No: is_duplicate_of is NaN and it has its own unique cluster_id (35662).
8. **What is unrealistic here?** — Token count is drawn from complexity, not from actual prompt length; use_case/task_type/department are sampled independently and may not align.

## Revision note

- Row id=1 is gemini-2.0-flash, code task, medium complexity, US-West, Marketing, RTX4090, 1 GPU, batch 1.
- Carbon intensity in the event exactly matches carbon_series for that hour/region.
- Tokens come from complexity distributions, not prompt text (key gotcha).
- Pre-call vs post-call split is the crux for training predictors without leakage.
- Energy is not stored in events.csv; derive it via the Layer 2 Tier 1 formula.
- task_type/use_case/department are sampled independently → possible misalignment (verified in code).