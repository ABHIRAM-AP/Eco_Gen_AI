# EcoGen-AI 5-Minute Demo Script

## Prerequisites
Make sure you are in the repository root:
```bash
cd /home/dev_abhiram/Documents/Eco_Gen_AI
```

Install dependencies if not already installed:
```bash
pip install -r requirements.txt
```

## Start the Platform
Run the FastAPI application:
```bash
uv run uvicorn main:root_app --reload --port 8000
```
Or:
```bash
python main.py
```
The server starts on `http://localhost:8000`.

Open your browser to `http://localhost:8000/dashboard`.

---

## Minute 0–1: Executive Dashboard (Executive Summary)

**What to show:** Load the dashboard landing page (`/dashboard`).

**What to click:** Browse the Executive Dashboard tab showing:
- Total Energy (kWh)
- Carbon Footprint (gCO2eq)
- Tokens Processed
- Energy per Token (μJ)
- Avg Grid Intensity (g/kWh)

**What this proves:** The platform aggregates all inference events into platform-wide KPIs for ESG visibility.

**API endpoint used:** `GET /analytics/summary`

---

## Minute 1–2: Layer 1 – Ingestion Feed

**What to show:** Click the "Layer 1: Ingestion Feed" tab.

**What to do:**
1. Click **"Log Event"** (or **"Log Event"** in the inline table).
2. Choose a preset:
   - `gemma-local` → Gemma-3 270M via Ollama (local/edge)
   - `gemini-cloud` → Gemini 1.5 Flash (cloud API)
   - `llama3-code` → LLaMA-3 8B
   - `sdxl-image` → SDXL Turbo image generation
3. Click **"Ingest & Compute"**.

**What to expect:** A new row appears in the ingestion event table with the model name, task type, tokens, runtime, power, region, provider, and tier (Tier 1 if power draw was measured, Tier 2 if it fell back to FLOPs estimation).

**API endpoints used:**
- `POST /ingest/event` — log an inference event
- `GET /ingest/events` — list all events

**Preset data source:** `static/js/app.js` — `applyPreset()` function (lines 848–894)

---

## Minute 2–3: Layer 2 – Benchmarks & Rankings

**What to show:** Click the "Layer 2: Benchmarks & Rankings" tab.

**What to look at:**
- **Task-Type Statistical Benchmarks:** energy/carbon stats (avg, p50, p95) per task type.
- **Model Efficiency Leaderboard:** models ranked from greenest (lowest gCO2eq/event) to highest.

**What this proves:** Layer 2 converts raw ingestion data into actionable efficiency metrics and cross-model comparison.

**API endpoints used:**
- `GET /analytics/benchmarks`
- `GET /analytics/by-model`

**Backend source:** `src/analytical_engine/calculators/benchmarks.py`

---

## Minute 3–4: Deep-Dive Audit on a Single Event

**What to do:** In the ingestion event table, click **"Deep Dive"** on any event row.

**What to see:** A modal showing:
- Total Energy (kWh) with computation tier badge
- Total Carbon (gCO2eq): Scope 2 (operational) + Scope 3 (embodied)
- Tokens / kWh efficiency
- Energy per Token (μJ)
- Power breakdown (active power, idle baseline, PUE)

**What this proves:** Per-event granularity shows exactly how much energy and carbon each inference consumed, plus the hardware-level details that drive the calculation.

**API endpoint used:** `GET /analytics/event/{event_id}`

**Backend source:** `src/analytical_engine/main.py` — `get_event_analytics()` function (line 217)

---

## Minute 4–5: What-If Simulator

**What to do:** Click the "What-If Simulator" tab.

1. Select a base inference event from the dropdown.
2. Adjust any of these levers:
   - **Target GPU Model** (e.g., T4 → RTX 4090 → CPU)
   - **Target Grid Region** (e.g., US → France → India → UK)
   - **Datacenter PUE** (1.10 → 1.20 → 1.40 → 1.60)
   - **Batch Size** (1, 4, 8, 16)
3. Click **"Execute What-If Simulation"**.

**What to see:** A before/after comparison showing:
- Baseline vs simulated energy (kWh)
- Baseline vs simulated carbon (gCO2eq)
- Energy reduction % and carbon reduction %
- List of changes applied

**What this proves:** Teams can test hardware, grid, and datacenter changes before deploying them, quantifying carbon savings upfront.

**API endpoint used:** `POST /analytics/simulate`

**Backend source:** `src/analytical_engine/main.py` — `simulate()` function (line 421)

---

## Quick Reference: All Endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `GET /` | GET | Platform health check |
| `GET /dashboard` | GET | Executive Dashboard HTML |
| `POST /ingest/event` | POST | Log an inference event (Layer 1) |
| `POST /ingest/hardware` | POST | Log a hardware snapshot (Layer 1) |
| `GET /ingest/events` | GET | List ingestion events |
| `GET /ingest/hardware` | GET | List hardware snapshots |
| `GET /analytics/summary` | GET | Platform-wide aggregate report |
| `GET /analytics/benchmarks` | GET | Per-task-type benchmarks |
| `GET /analytics/by-model` | GET | Model efficiency rankings |
| `GET /analytics/by-provider` | GET | Cross-provider comparison |
| `GET /analytics/by-department` | GET | Department ESG attribution |
| `GET /analytics/carbon-trend` | GET | Carbon intensity time series |
| `POST /analytics/simulate` | POST | What-if simulation |
| `GET /analytics/event/{id}` | GET | Per-event energy & carbon deep dive |
| `GET /policy` | GET | Active policy profile |

**Policy configuration:** Edit `policies/default.json` or `policies/strict_example.json` to change row filtering, field masking, output gating, and calculation flags.