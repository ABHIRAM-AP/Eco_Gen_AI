# Phase 1 — Big Picture: `Synthetic_Data_Generator ` (note the trailing space)

**Audience:** someone starting from zero, explaining to a project guide.

---

## 1. What problem it solves, and why real data isn't enough

EcoGen-AI (Layer 3) trains machine-learning models: a **prompt complexity classifier**, an **energy/latency predictor**, a **carbon-intensity forecaster**, and a **semantic cache**. Training needs lots of labeled examples — tens of thousands of "inference events" (one AI request = one event) with known prompt text, complexity, hardware, region, and energy/carbon numbers.

Real data is scarce: the real `ecogen.db` has only a handful of real events (the README says ~7). That is far too few to train or evaluate ML models. The generator creates a large, labeled, realistic-but-synthetic dataset so Layer 3 can be developed and tested before real data arrives.

Caveat (from README): **models trained on this data learn the simulator, not reality.** Real events are evaluation-only.

## 2. What "synthetic data" is

**Synthetic data** = data that is *made up* by a program (a simulator) rather than collected from the real world, but shaped to look like real data.

Everyday example: a flight simulator is not a real plane, but it behaves enough like one to train pilots. Similarly, this generator is a "data simulator" that produces fake-but-realistic AI inference events.

**Pros:** unlimited volume, fully labeled, reproducible (fixed seed), no privacy risk, can inject controlled scenarios (spikes, outliers), runs locally and in Colab.
**Limits:** it encodes the programmer's assumptions; models may overfit to those assumptions; it cannot capture unknown real-world effects. Metrics are optimistic until validated on real data (not verified otherwise).

## 3. What an "event" is

One **event** = one recorded AI inference call: which model ran, on what hardware, in which region, for which department, with how many input/output tokens, how long it took, how much power it drew, and the resulting energy/carbon/cost.

Sample event (one row, 20 columns):
`id=1, model_name=gemini-2.0-flash, task_type=chat, tokens_in=55, tokens_out=90, runtime_sec=0.12, power_draw_watts=120.5, carbon_intensity=240.0, region=UK, timestamp=2026-09-14 09:12:34, provider=gemini, pue=1.15, gpu_model=T4, num_gpus_used=1, batch_size=1, cost_usd=0.00004, department=Engineering, use_case=syn_chatbot, param_count_b=30.0, active_param_count_b=30.0`

## 4. Key terms

- **Token:** a chunk of text (roughly a word or part of a word) that a model reads/writes. More tokens = more work.
- **Inference:** running a trained model to produce an answer (as opposed to training it).
- **Carbon intensity:** grams of CO2 emitted per kWh of electricity (gCO2/kWh). Varies by region and time.
- **PUE (Power Usage Effectiveness):** data-center overhead factor; total facility power / IT power. ≥1.0; e.g. 1.2 means 20% overhead.
- **Seed:** a number that fixes the random number generator, so the same seed always produces the same data (reproducibility).
- **Complexity (simple/medium/complex):** how hard the prompt is; drives token counts.
- **Cluster ID:** groups prompts that are semantically the same (duplicates/paraphrases) — used to train the semantic cache.
- **TTFT (time to first token):** delay before the model starts responding.
- **TDP (thermal design power):** max power a GPU can draw (watts).
- **Outlier/cold start:** rare (~1%) event with ~5× latency.

## 5. Inputs and outputs (high level)

**Inputs:** a config (number of events, days, seed, start date, output dir) plus optional overrides (prompt pool CSV, DB path). No real data required.
**Outputs (3 CSVs):**
- `events.csv` — 20-column event table (matches real DB schema).
- `prompts.csv` — prompt text + complexity + cluster_id + is_duplicate_of.
- `carbon_series.csv` — hourly carbon intensity per region.
Optional: insert events into a SQLite DB (with backup + `--confirm`).

## 6. Pipeline (Mermaid) and file roles

```mermaid
flowchart LR
  A[config.py] --> B[carbon.py: hourly carbon series]
  A --> C[traffic.py: timestamps + dept + model/GPU]
  C --> D[prompts.py: prompt text + complexity + clusters]
  B --> E[simulator.py: runtime, power, cost, energy]
  C --> E
  D --> E
  E --> F[generate.py: CLI, save CSVs, optional DB insert]
  F --> G[validate.py: checks + plots]
```

File roles (one line each):
- `config.py` — all constants (models, GPUs, regions, defaults, knobs).
- `carbon.py` — hourly gCO2/kWh series per region (daily cycle, weekend, noise, spikes).
- `traffic.py` — event timestamps with department profiles; assigns model/GPU/batch/region.
- `prompts.py` — template-based prompts tagged by complexity/task; ~15% duplicates via cluster_id.
- `simulator.py` — physics simulation: runtime, power, cost, energy (uses Layer 2 formula).
- `generate.py` — CLI entry point; orchestrates steps; saves CSVs; optional DB insert.
- `validate.py` — schema/range/determinism checks + 5 diagnostic PNGs.
- `tests/test_synthetic.py` — pytest suite (reproducibility, schema, bounds, relationships).
- `tests/__init__.py` — package marker (not verified beyond this).

## 7. Which Layer 3 models can use the data

- **Prompt Complexity Classifier** → uses `prompts.csv` (prompt text → simple/medium/complex).
- **Energy/Latency Predictor** → uses `events.csv` (prompt + model + hardware → runtime, power, energy).
- **Grid Carbon-Intensity Forecaster** → uses `carbon_series.csv` (hourly gCO2/kWh per region).
- **Semantic Cache** → uses `prompts.csv` (cluster_id groups duplicates/paraphrases).

## 8. 2-minute spoken explanation

"EcoGen-AI's Layer 3 needs training data for four ML models, but real data is tiny — only a few events. So we built a synthetic data generator that simulates realistic AI inference events. It produces three CSVs: events, prompts, and an hourly carbon series. The simulator uses physics-style formulas — runtime depends on tokens and GPU speed, power on GPU load and utilization, and energy reuses Layer 2's formula. Carbon intensity follows daily cycles and regional bases like India being dirtier than Norway. About 15% of prompts are duplicates to train a semantic cache. Everything is seeded, so runs are reproducible, and it runs locally or in Colab. But because the data comes from a simulator, models learn the simulator — real events are reserved for evaluation only."

## Viva questions and answers

1. **Why not just use real data?** — Too few real events (~7); not enough to train ML models.
2. **What makes it "synthetic"?** — Generated by a program/simulator, not collected from real usage.
3. **What is an event?** — One recorded AI inference call with model, hardware, region, tokens, runtime, power, energy, carbon, cost.
4. **How is reproducibility achieved?** — A fixed random seed (default 42) drives all randomness.
5. **Which Layer 3 models use this data?** — Complexity classifier, energy/latency predictor, carbon forecaster, semantic cache.
6. **Why does Norway have lower carbon than India?** — Different grid mixes; base values 30 vs 650 gCO2/kWh.
7. **What is PUE?** — Data-center overhead factor; total power / IT power, ≥1.0.
8. **Can models be evaluated on synthetic data?** — No; synthetic is for training only. Real events are the only valid test set.

## Revision note

- Folder name has a trailing space: `Synthetic_Data_Generator ` (with space).
- Three outputs: events.csv (20 cols), prompts.csv (5 cols), carbon_series.csv (3 cols).
- Key files: config, carbon, traffic, prompts, simulator, generate, validate, tests.
- Seed default 42; events default 50,000 over 90 days; ~15% duplicate prompts.
- Energy reuses Layer 2 Tier 1 formula (verified in simulator.py).
- Models learn the simulator — metrics optimistic until real-data validation.
- Import path in README says `layer3.synthetic...` (not verified against actual repo layout; actual folder is top-level `Synthetic_Data_Generator `).