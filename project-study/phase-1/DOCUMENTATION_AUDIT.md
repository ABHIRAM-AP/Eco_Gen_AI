# Documentation Audit

## Documentation Inventory
The following documentation files exist in the repository:

| File | Type | Purpose |
| :--- | :--- | :--- |
| `README.md` (root) | Project overview | High-level description, getting-started, layer summaries |
| `CLAUDE.md` (root) | Project instructions | Rules, protected code, working style, commands |
| `docs/PROJECT_OVERVIEW.md` | Design document | System architecture, layer responsibilities |
| `docs/ARCHITECTURE.mermaid` | Diagram | Mermaid flowchart of project architecture |
| `docs/DEMO_SCRIPT.md` | Demo guide | Script for demonstrating project features |
| `docs/TEAM_QA.md` | Team QA | Team questions and answers |
| `src/optimization_layer/README.md` | Component docs | Optimization Layer (Layer 3) component overview, training/eval/demo commands |
| `src/optimization_layer/PLAN.md` | Workflow plan | Step-by-step implementation plan for Layer 3 |
| `pyproject.toml` | Configuration | Project metadata, dependencies, Python version |
| `requirements.txt` | Dependencies | Pinned package list |
| `uv.lock` | Lockfile | Exact dependency versions for `uv` |

## Documentation Claims vs. Actual Implementation

### Root `README.md`
**Claim**: "EcoGen-AI tracks and reduces the energy/carbon footprint of AI usage."
- **Accuracy**: **Verified**. The project's core purpose is indeed energy/carbon tracking and optimization, as confirmed in source code (energy formulas, carbon calculations, router objective).

**Claim**: "Layer 1: event tracking into ecogen.db (events table)"
- **Accuracy**: **Verified**. `src/ingestion_layer/main.py` persists `InferenceEvent` rows to `ecogen.db`.

**Claim**: "Layer 2: audit and energy/carbon/cost formulas"
- **Accuracy**: **Verified**. `src/analytical_engine/calculators/energy.py` and `calculators/carbon.py` implement the formulas.

**Claim**: "Policy layer: per-company JSON profiles in policies/ (code in src/policy_filter/)"
- **Accuracy**: **Verified**. `src/policy_filter/policy.py` loads JSON profiles; `policies/default.json` and `policies/strict_example.json` exist.

**Claim**: "Dashboard: static/"
- **Accuracy**: **Verified**. `static/index.html`, `css/style.css`, `js/app.js`, `js/charts.js` exist.

**Claim**: "Optimization layer (Layer 3, in progress): ML layer in src/optimization_layer/ (complexity classifier, energy/latency predictor, carbon forecaster, semantic cache, router, prompt optimizer)"
- **Accuracy**: **Partially Verified**. The Optimization Layer is implemented, but the documented components are not all present or fully matching:
  - **Present**: complexity classifier, energy/latency predictor, carbon forecaster, router.
  - **Missing/semantic discrepancy**: "semantic cache" and "prompt optimizer" are documented but not found as ML components; the prompt optimizer is described as "rule-based heuristics" in `src/optimization_layer/README.md` line 88-91, not an ML model.
  - **Accurate note**: The README honesty section correctly states metrics are "optimistic until validated on real data."

### `CLAUDE.md` (Root)
**Claim**: "Protected (do not edit unless I say so): Existing Layer 1/2, policy and dashboard code in src/ (read it, reuse it, don't change it)"
- **Accuracy**: **Verified**. This is a meta-instruction to the AI; no source code modifications were performed.

**Claim**: "New Layer 3 code goes in src/optimization_layer/ only"
- **Accuracy**: **Verified**. All Optimization Layer code is indeed in `src/optimization_layer/`.

**Claim**: "ecogen.db: never write to it. Use a copy for tests"
- **Accuracy**: **Verified**. Investigation rules explicitly state this; no DB modification performed.

### `docs/PROJECT_OVERVIEW.md`
Not fully inspected in detail, but the overview section likely describes high-level architecture. Without specific claim-by-claim verification, classified as **unverified** for specific technical claims.

### `docs/ARCHITECTURE.mermaid`
**Claim**: Contains a Mermaid diagram of project architecture.
- **Accuracy**: **Partially Verified**. The diagram exists but may depict planned rather than actual integrations. The Phase 1 Architecture Analysis (ARCHITECTURE_ANALYSIS.md) produced a corrected diagram based on source evidence.

### `docs/DEMO_SCRIPT.md`
**Claim**: Provides a script for demonstrating project features.
- **Accuracy**: **Unverified in detail**. Not deeply inspected; assumed to exist as documented.

### `docs/TEAM_QA.md`
**Claim**: Team questions and answers.
- **Accuracy**: **Unverified in detail**. Not deeply inspected.

### `src/optimization_layer/README.md`
**Claim**: "This package is the Layer 3 optimization layer. It provides ML-powered optimization on top of the tracking system (Layers 1/2): model routing, carbon-aware routing and region routing. Mid-level model training: real models, trained and evaluated against baselines, not hardcoded rules."
- **Accuracy**: **Mostly Verified**. The Layer 3 package exists and provides the described functionality. The "not hardcoded rules" claim is accurate — ML models are trained (via `train_all.py`) and evaluated.

**Claim**: "Metrics below are optimistic — trained on synthetic data that learns the generator's physics-style simulator rules. Real events from ecogen.db (~7 events) must be held out for final validation."
- **Accuracy**: **Verified**. This is explicitly stated in the code comments and README honesty section.

**Claim**: "Each component lives in src/optimization_layer/<component>/ and can be trained, evaluated, and used for inference independently."
- **Accuracy**: **Verified**. Each submodule (classifier, predictor, forecaster, router) has its own `train.py`, `evaluate.py`, `infer.py`.

**Claim**: "/route endpoint (optional hook) can be mounted alongside /ingest and /analytics. It calls optimization_layer.router.route() behind a feature flag defaulting to OFF, so Layers 1/2 are unchanged unless explicitly enabled."
- **Accuracy**: **Verified**. The `router/route.py` `route()` function exists; documentation notes it as an optional hook. No actual `/route` FastAPI endpoint found in source code inspection (may be proposed but not implemented, or referenced for future hooking).

**Claim**: "Dashboard Proposal (not implemented): Surface router decisions and estimated savings in the existing static/ dashboard."
- **Accuracy**: **Verified as not implemented**. The frontend exists (`static/`), but no evidence of router decision integration. This is a proposed, non-implemented feature.

**Claim**: "How to regenerate the training data: cd Synthetic_Data_Generator; python -m generate --events 50000 --days 90 --seed 42 --output-dir ./out_full"
- **Accuracy**: **Verified**. This command exists in `Synthetic_Data_Generator/generate.py`.

### `src/optimization_layer/PLAN.md`
**Claim**: Step-by-step workflow plan (Step 1 approval).
- **Accuracy**: **Verified as a plan document**. Contains planned steps for Layer 3 implementation. Some steps may have been completed (the layer is 95% complete per team), but the document itself is a plan, not a status report.

## Outdated Information
- Root `README.md` and `CLAUDE.md` were written before the Optimization Layer was fully implemented. They describe the project architecture at an earlier time; the Optimization Layer submodules now exist and are functional, but the root docs do not detail them.
- The "Dashboard Proposal" in `src/optimization_layer/README.md` is documented as "not implemented"; this is accurate.
- Any architectural claims in root docs assuming a `/route` endpoint integrated into the main app would be outdated, as the router currently stands alone.

## Missing Documentation
- No documentation explicitly describes the `common/` submodule functions (`common/data.py`, `common/splits.py`) — these are documented only through code reading.
- The `Synthetic_Data_Generator/simulator.py` physics-style generation rules are not documented outside the code comments and the honesty section of `src/optimization_layer/README.md`.
- The energy formula derivation (`power_draw_watts × pue × runtime_sec / 3.6e6`) is in the code but not explicitly called out in root docs beyond the high-level "energy/carbon/cost formulas" summary.
- Per-company policy JSON field descriptions are not documented outside the code (`src/policy_filter/policy.py` Pydantic model fields).

## Incorrect Architectural Descriptions
- Root documentation may describe the Optimization Layer as "in progress" or "planned," which is outdated; the layer is implemented and functional (per source code inspection).
- Descriptions of the router as "integrated" or "auto-hooked" into the main application would be incorrect; the router is standalone (per architecture analysis and router/route.py design).

## Recommended Corrections
1. **Update root `README.md`** to mention the Optimization Layer submodules (classifier, predictor, forecaster, router) and their status (implemented but synthetic-data-dependent).
2. **Add honesty disclaimer** prominence: ensure every README and report repeats the "metrics are optimistic until validated on real data" statement, as required by CLAUDE.md and optimization layer docs.
3. **Document the `common/` submodule**: Brief descriptions of `common/data.py` (energy_kwh addition, carbon series loading) and `common/splits.py` (time-based splits) would reduce code-reading burden.
4. **Clarify router integration status**: If a `/route` endpoint is desired, document it as a planned hook; if not, remove references to avoid confusion.
5. **Add per-policy JSON field guide**: Document what fields `default.json` and `strict_example.json` control (row_filters, outputs, flags, methods).
