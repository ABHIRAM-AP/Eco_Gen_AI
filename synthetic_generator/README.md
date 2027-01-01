# Layer 3 Synthetic Data Generator

Generates realistic, labeled synthetic inference events for training EcoGen-AI Layer 3 models:
1. **Prompt Complexity Classifier** — predicts simple/medium/complex from prompt text
2. **Energy/Latency Predictor** — predicts runtime, power, energy from prompt + model + hardware
3. **Grid Carbon-Intensity Forecaster** — predicts hourly gCO2/kWh per region
4. **Semantic Cache** — detects duplicate/paraphrase prompts via cluster_id

## Quick Start

```bash
# Generate 50k events (default) to CSV
cd /path/to/Eco_Gen_AI
python -m layer3.synthetic.generate

# Or with custom parameters
python -m layer3.synthetic.generate --events 10000 --days 30 --seed 123 --output-dir ./my_out

# Insert into SQLite database (requires --confirm, makes backup first)
python -m layer3.synthetic.generate --to-db ./ecogen.db --confirm

# Validate output
python -m layer3.synthetic.validate

# Run tests
python -m pytest layer3/synthetic/tests/ -v
```

## Output Files

| File | Description |
|------|-------------|
| `events.csv` | 20-column event table matching `inference_events` schema exactly |
| `prompts.csv` | Prompt text + complexity + cluster_id for semantic cache training |
| `carbon_series.csv` | Hourly carbon intensity (gCO2/kWh) for all 5 regions |

### Events Schema (matches real DB exactly)
```
id, model_name, task_type, tokens_in, tokens_out, runtime_sec,
power_draw_watts, carbon_intensity, region, timestamp, provider,
pue, gpu_model, num_gpus_used, batch_size, cost_usd, department,
use_case, param_count_b, active_param_count_b
```
- **No** `company`, `prompt_text`, or `is_synthetic` columns
- Synthetic rows marked by `use_case` prefixed with `syn_`

### Prompts Schema
```
event_id, prompt, complexity (simple|medium|complex), cluster_id, is_duplicate_of
```
- `event_id` matches `events.id`
- `cluster_id`: same cluster = semantic duplicates (for cache training)
- `is_duplicate_of`: nullable FK to original event_id
- ~15% of events are repeats/paraphrases

### Carbon Series Schema
```
timestamp, region, carbon_intensity_gco2_per_kwh
```
- Hourly UTC timestamps
- 5 regions: UK, India, Germany, US-West, Norway
- Used to train the carbon forecaster

## Configuration

All defaults in `config.py`, overridable via CLI:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--events` | 50,000 | Number of events to generate |
| `--days` | 90 | Time span in days |
| `--seed` | 42 | Random seed (fully reproducible) |
| `--start-date` | 2026-09-14 | Start date (YYYY-MM-DD) |
| `--output-dir` | layer3/synthetic/out_full | Output directory |
| `--to-db` | (none) | SQLite DB path to insert into |
| `--confirm` | false | Required with `--to-db` |
| `--prompt-pool` | (none) | Path to external prompt pool CSV |

### Prompt Pool (Optional)
Provide a CSV with a `prompt` column to inject real prompts:
```bash
python -m layer3.synthetic.generate --prompt-pool data/prompt_pool.csv
```
These are used for paraphrase generation in duplicate events.

## Simulator Logic (Physics-Style, Not Random)

### Carbon Intensity (`carbon.py`)
```
hourly_ci = base * daily_cosine(evening_peak) * weekend_factor * AR1_lognormal_noise * spike_events
```
- Base per region: UK=200, India=650, Germany=380, US-West=250, Norway=30
- Daily cycle: 30% amplitude, peak at 19:00 UTC
- Weekend: 15% dip
- AR(1) noise: φ=0.7, σ=0.15 (lognormal)
- Spikes: 0.1%/hour chance, 6-24h duration, 2-5x multiplier
- Minimum clipped at 5 gCO2/kWh

### Traffic/Timestamps (`traffic.py`)
- Department-specific hourly profiles (Engineering 9-17, Support longer, Research evening/night)
- Weekday weight 1.0, weekend 0.3
- Slow upward trend (0.1%/day)
- Daily spikes (5%/day chance)

### Prompts (`prompts.py`)
- Template-based with slot filling per task_type × complexity
- 6 task types: chat, summarization, code, extraction, reasoning, translation
- 3 complexity levels driving token count (lognormal)
- ~15% semantic duplicates via cluster_id

### Physics Simulation (`simulator.py`)
```
runtime = ttft + tokens_out / (base_tps * gpu_speed / batch_penalty) * lognormal_noise
power = gpu_load_watts * utilization * num_gpus
cost = API pricing (gemini) or GPU-hour * runtime (ollama)
energy_kWh = (power - idle) * runtime * PUE * num_gpus / 3.6e6  (Layer 2 Tier 1 formula)
carbon = energy * carbon_intensity_from_series
```
- Model choice correlates with complexity/department (not deterministic)
- Utilization: 55-75% (small), 65-85% (medium), 75-95% (large)
- Batch size: mostly 1, sometimes 2-8
- num_gpus: mostly 1, rarely 2-4 for largest model
- 1% cold-start outliers (5x latency)
- 0.5% missing optional values

## Reused from Repository

| Component | Source |
|-----------|--------|
| GPU TDP / Peak TFLOPS / Embodied Carbon | `src/analytical_engine/models/gpu_tdp_map.py` |
| Tier 1 / Tier 2 Energy Formulas | `src/analytical_engine/calculators/energy.py` |
| Event Schema (20 columns) | `src/ingestion_layer/models/model.py` |
| Regional Carbon Fallbacks | `src/ingestion_layer/collectors/carbon_api.py` |
| Model Param Maps | `src/ingestion_layer/collectors/gen_ai_data.py` |

## Requirements
- Python 3.10+
- numpy, pandas, matplotlib, tqdm
- No heavy ML dependencies

## Running in Colab / Notebook

```python
from layer3.synthetic.generate import main

# Generate with custom config
main(events=10000, days=30, seed=42, output_dir="/content/out")

# Or import components directly
from layer3.synthetic.config import get_config
from layer3.synthetic.generate import generate_synthetic_data

config = get_config(num_events=5000, num_days=14, seed=42)
events_df, prompts_df, carbon_df = generate_synthetic_data(config)
```

## Validation

```bash
python -m layer3.synthetic.validate
```
Checks:
- ✅ Schema matches real events table exactly
- ✅ No NaN in required columns
- ✅ Row counts match config
- ✅ Per-region mean carbon near base values
- ✅ Norway << India carbon intensity
- ✅ Runtime/energy rise with tokens and params
- ✅ Complex prompts > simple prompts in tokens
- ✅ Repeat rate ~15%
- ✅ Deterministic output for same seed (hash compare)
- 📊 Generates 5 diagnostic PNGs

## Tests

```bash
python -m pytest layer3/synthetic/tests/ -v
```
Tests cover: reproducibility, schema, carbon bounds, monotonic relationships, complexity-token coupling, repeat rate, value ranges, provider consistency, temporal consistency.

## ⚠️ Important Limitation

**Models trained on this data learn the simulator, not reality.**

The synthetic data is generated from a physics-style simulator with known parametric relationships (e.g., `runtime ∝ tokens_out / gpu_speed`, `carbon = base * daily_cycle * noise`). Any model trained on this data will learn these exact functional forms.

**For evaluation, you MUST hold out real events from `ecogen.db`** — the ~7 real events (or future real data) are the only valid test set. Synthetic data is for training/augmentation only; never evaluate on it.

## Directory Structure
```
layer3/synthetic/
├── config.py          # All configurable constants
├── carbon.py          # Hourly carbon intensity series
├── traffic.py         # Event timestamp generation
├── prompts.py         # Prompt template generator
├── simulator.py       # Physics simulation (runtime, power, cost, energy)
├── generate.py        # CLI entry point
├── validate.py        # Sanity checks + diagnostic plots
├── README.md          # This file
└── tests/
    ├── __init__.py
    └── test_synthetic.py  # Pytest suite
```

## Extending

### Add a Model
Edit `config.py` → `MODELS` tuple, add `ModelConfig` with name, provider, params, pricing, throughput.

### Add a GPU
Edit `config.py` → `GPUS` tuple, add `GPUConfig` with watts, speed multiplier, $/hr.

### Add a Region
Edit `config.py` → `REGIONS` tuple, add `RegionConfig` with base carbon and PUE.

### Modify Simulator Logic
Edit `simulator.py` → `simulate_event()` function.

## License
Part of EcoGen-AI project.