# EcoGen-AI — Team Q&A (20 Questions)

20 likely questions from a viewer or examiner, split into beginner and technical, with short answers grounded in the code.

## Beginner Questions (1–10)

**Q1. What problem does EcoGen-AI solve?**
**A:** There is no standardized, real-time way to measure the energy and carbon cost of running Generative AI models (like LLMs and image generators). EcoGen-AI tracks inference events — model name, tokens, runtime, power draw, region, and provider — then computes energy in kWh and carbon in gCO2eq so teams can report ESG impact and optimize for greener AI.
- Source: [`README.md`](README.md), [`main.py`](main.py) module docstring, [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md)

**Q2. What are the two main layers and what does each do?**
**A:** Layer 1 (Ingestion) intercepts LLM calls and logs runtime, tokens, power draw, and regional carbon intensity into `ecogen.db`. Layer 2 (Analytical Engine) reads those events and computes energy (kWh), carbon (gCO2eq), benchmarks, rankings, department attribution, and what-if simulations.
- Source: [`main.py`](main.py:31–101), [`src/ingestion_layer/main.py`](src/ingestion_layer/main.py), [`src/analytical_engine/main.py`](src/analytical_engine/main.py)

**Q3. How do I run the platform locally?**
**A:** From the repo root: `uv run uvicorn main:root_app --reload --port 8000` or `python main.py`. Then open `http://localhost:8000/dashboard`.
- Source: [`main.py`](main.py:11–13, 104–105)

**Q4. What database does it use and where is it?**
**A:** SQLite database stored at `./ecogen.db`, initialized automatically on startup via `init_database()` in [`src/ingestion_layer/database/db.py`](src/ingestion_layer/database/db.py).

**Q5. What are Tier 1 and Tier 2 energy computation?**
**A:** Tier 1 uses actual measured power draw (`P_active − P_idle`). Tier 2 falls back to FLOPs estimation when power is unmeasured: `FLOPs ≈ 2 × active_params × tokens`. See [`src/analytical_engine/calculators/energy.py`](src/analytical_engine/calculators/energy.py:37–102).

**Q6. What does Scope 2 vs Scope 3 carbon mean?**
**A:** Scope 2 is operational carbon from electricity: `energy_kwh × grid_carbon_intensity`. Scope 3 is embodied carbon — GPU manufacturing emissions amortized over the hardware lifespan and event runtime. See [`src/analytical_engine/calculators/carbon.py`](src/analytical_engine/calculators/carbon.py:38–101).

**Q7. Which regions does it support for carbon intensity?**
**A:** US-CAL-CISO, UK, FR, DE, IN, and others via WattTime API (US/global), UK National Grid API, and curated fallback values in [`src/ingestion_layer/collectors/carbon_api.py`](src/ingestion_layer/collectors/carbon_api.py:12–19).

**Q8. What providers can I track?**
**A:** Ollama (local), Google Gemini Cloud, OpenAI Cloud, HuggingFace — selected when logging an event. See the provider dropdown in [`static/index.html`](static/index.html:753–758).

**Q9. What is the Policy Filter?**
**A:** A layer between Layer 1 and Layer 2 that loads JSON policy profiles from `/policies/` to filter rows, mask fields, gate outputs, and override calculation parameters like PUE and carbon intensity. See [`src/policy_filter/policy.py`](src/policy_filter/policy.py:98–150).

**Q10. Can I simulate carbon savings before making changes?**
**A:** Yes — the `/analytics/simulate` endpoint lets you swap GPU, region, PUE, batch size, and more on a base event, returning original vs simulated energy/carbon and percentage reductions. See [`src/analytical_engine/main.py`](src/analytical_engine/main.py:421–550).

---

## Technical Questions (11–20)

**Q11. How does energy calculation work in Tier 1?**
**A:** `E = ((P_active − P_idle) × runtime_sec × PUE × num_gpus) / 3,600,000` — incremental power above idle, scaled by runtime, PUE, and GPU count, converted from watt-seconds to kWh. Source: [`src/analytical_engine/calculators/energy.py`](src/analytical_engine/calculators/energy.py:37–53).

**Q12. How does energy calculation work in Tier 2?**
**A:** FLOPs ≈ 2 × active_param_count_b × 1e9 × total_tokens. Utilization = FLOPs / (peak_TFLOPS × runtime_sec × 1e12), clamped to 0–1, then multiplied by a 0.45 hardware efficiency coefficient and GPU TDP to estimate active power, then the same Tier 1 formula applies. Source: [`src/analytical_engine/calculators/energy.py`](src/analytical_engine/calculators/energy.py:56–102).

**Q13. What GPU hardware data is used and where?**
**A:** TDP (peak watts), embodied carbon (gCO2eq manufacturing), lifespan (years), and peak TFLOPS are stored in [`src/analytical_engine/models/gpu_tdp_map.py`](src/analytical_engine/models/gpu_tdp_map.py:18–150). Lookup functions `get_gpu_tdp()`, `get_gpu_embodied_carbon()`, `get_gpu_peak_tflops()` fall back to "unknown" values if the model isn't found.

**Q14. How does the dashboard fetch data?**
**A:** [`static/js/app.js`](static/js/app.js) calls Layer 2 endpoints (`/analytics/summary`, `/analytics/by-model`, `/analytics/by-department`, `/analytics/by-provider`, `/analytics/carbon-trend`, `/analytics/benchmarks`) and Layer 1 endpoints (`/ingest/events`, `/ingest/hardware`) on page load and refresh, rendering results with Chart.js.

**Q15. How does policy filtering work end-to-end?**
**A:** `get_company_policy()` resolves the policy by `X-Company-ID` header → `?company_id` → `?profile` → "default". `build_filtered_event_query()` applies SQL row filters and `load_only` column projection. `filter_events()` applies in-memory row filtering, field masking, and PUE/carbon intensity overrides. Source: [`src/policy_filter/policy.py`](src/policy_filter/policy.py:131–302).

**Q16. What happens if carbon intensity is missing for an event?**
**A:** Layer 2 falls back to a global average of 436 gCO2eq/kWh (IEA 2023). Layer 1 first tries WattTime/UK Grid APIs, then falls back to regional averages (e.g., US-CAL-CISO=385, IN=710). Source: [`src/analytical_engine/calculators/carbon.py`](src/analytical_engine/calculators/carbon.py:31, 60–64) and [`src/ingestion_layer/collectors/carbon_api.py`](src/ingestion_layer/collectors/carbon_api.py:110–130).

**Q17. How does the decorator-based tracking work?**
**A:** `@track_inference()` wraps an LLM call function, measures wall-clock runtime, extracts token usage from the response (provider-specific for Gemini/Ollama), samples power draw, and POSTs the event to `/ingest/event`. Source: [`src/ingestion_layer/collectors/gen_ai_data.py`](src/ingestion_layer/collectors/gen_ai_data.py:133–205).

**Q18. What are the known gaps or risks?**
**A:** (1) Heavy dependence on external carbon intensity APIs (WattTime, UK Grid) which may be offline or rate-limited; fallbacks are used but are approximations. (2) Tier 2 FLOPs estimation is less accurate than measured power — it assumes 45% GPU utilization and theoretical peak TFLOPS. (3) The README.md is empty, so there is no standalone project documentation. (4) The `ecogen.db` schema migration uses `ALTER TABLE` which cannot remove columns, only add them.

**Q19. How are model parameter counts resolved?**
**A:** Via `MODEL_PARAM_MAP` (total params in billions) and `MOE_ACTIVE_PARAM_MAP` (active params for MoE models like Mixtral/DeepSeek) in [`src/ingestion_layer/collectors/gen_ai_data.py`](src/ingestion_layer/collectors/gen_ai_data.py:10–66). For dense models, active params = total params.

**Q20. What test data is included and how is it used?**
**A:** `test_events.csv` contains ~50+ synthetic inference events with full columns (model, task_type, tokens, runtime, power, carbon_intensity, region, provider, PUE, GPU, cost, department, etc.). `test_carbon.csv` contains hourly regional carbon intensity data for Germany, India, Norway, UK, and US-West over multiple days. `tests/test.py` exercises the Gemini and Ollama decorator tracking. Source: [`tests/test.py`](tests/test.py), [`test_events.csv`](test_events.csv), [`test_carbon.csv`](test_carbon.csv).

---

## How to Use This Document

Each answer cites the exact file and line range so you can verify the claim against the codebase. If you are unsure about something not covered here, check the source files first before guessing — the code is the source of truth.