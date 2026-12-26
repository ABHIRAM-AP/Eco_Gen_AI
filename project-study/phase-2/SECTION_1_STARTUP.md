# Phase 2, Section 1 — Application Entry and Startup

## 1. Root Application (`main.py`)

### What happens when `main.py` is executed

When `main.py` is run (via `python main.py` or `uv run uvicorn main:root_app`), the following occurs in order:

1. **Environment loading**: `load_dotenv()` loads variables from `.env` (line 26).
2. **Path setup**: `BASE_DIR` and `STATIC_DIR` are resolved (lines 28-29).
3. **Sub-app imports**: `src.ingestion_layer.main` and `src.analytical_engine.main` are imported (lines 31-32). This triggers creation of their FastAPI instances and registers their routes.
4. **Root app creation**: `root_app = FastAPI(...)` (line 35).
5. **CORS middleware**: Added via `add_middleware()` (lines 49-55).
6. **Route registration**: `/dashboard`, `/` endpoints defined (lines 79-95).
7. **Mounting**: `/static`, `/ingest`, `/analytics` mounted (lines 99-101).
8. **Server start**: If run directly, `uvicorn.run(...)` starts the server (line 104-105).

### FastAPI Application Created
- `root_app` (line 35) — title: "EcoGen-AI Platform", version 2.0.0.

### Applications/Routers Mounted
| Line | Mount Call | Path | Target |
| :--- | :--- | :--- | :--- |
| 99 | `root_app.mount("/static", ...)` | `/static` | `StaticFiles(directory=str(STATIC_DIR))` |
| 100 | `root_app.mount("/ingest", ...)` | `/ingest` | `ingestion_app` (from `src.ingestion_layer.main`) |
| 101 | `root_app.mount("/analytics", ...)` | `/analytics` | `analytics_app` (from `src.analytical_engine.main`) |

### Startup/Shutdown Handling
- **No explicit lifespan handler** in `main.py`. The `@app.on_event("startup")` in `src/ingestion_layer/main.py` (line 21) handles database initialization when the ingestion app starts.
- The analytical engine app (`src/analytical_engine/main.py`) has **no startup event** — it relies on the ingestion layer's database being already initialized.

### Relationship Between Root and Layers
- Root app is the **single ASGI entry point**. It mounts Layer 1 and Layer 2 as sub-applications.
- Layer 1 and Layer 2 are **independent FastAPI apps** that share the same `ecogen.db` database file.
- Layer 3 (Optimization) is **NOT imported or mounted** by the root app. It is entirely standalone.

---

## 2. Individual Application Entry Points

### `src/ingestion_layer/main.py`
- **Type**: FastAPI web application.
- **Responsibility**: Receives HTTP requests for event/hardware ingestion; persists to DB.
- **Startup**: `on_startup()` (line 21) calls `init_database()` from `src/ingestion_layer/database/db.py`.
- **Endpoints**: `/event`, `/ingest/event`, `/hardware`, `/ingest/hardware`, `/events`, `/events/{id}`, `/hardware`, `/hardware/{id}`.

### `src/analytical_engine/main.py`
- **Type**: FastAPI web application.
- **Responsibility**: Computes energy/carbon metrics; serves analytics endpoints.
- **Startup**: No explicit startup event. Relies on ingestion layer's DB initialization.
- **Endpoints**: `/`, `/policy`, `/event/{id}`, `/summary`, `/benchmarks`, `/by-model`, `/by-provider`, `/by-department`, `/carbon-trend`, `/simulate`.

### `src/optimization_layer/train_all.py`
- **Type**: Standalone Python script (not a web app).
- **Responsibility**: Trains all Layer 3 ML models (classifier, predictor, forecaster) and saves artifacts.
- **Entry point**: `main()` function (line 144); called via `if __name__ == "__main__": main()` (line 153).
- **Execution**: `python -m src.optimization_layer.train_all` or `python -m layer3.optimization_layer.train_all`.

### `src/optimization_layer/evaluate_all.py`
- **Type**: Standalone Python script (not a web app).
- **Responsibility**: Evaluates trained models and writes report.md + PNG charts.
- **Entry point**: `main()` function (line 298); called via `if __name__ == "__main__": main()` (line 306).

### Other Entry Points
- `src/ingestion_layer/database/migrate.py`: Standalone migration script (run via `python -m src.ingestion_layer.database.migrate`).
- `src/optimization_layer/demo_route.py`: Demo script for routing (not deeply inspected).

---

## 3. Application Initialization

### Database Initialization
- **When**: When the ingestion FastAPI app starts (via `@app.on_event("startup")` in `src/ingestion_layer/main.py` line 21).
- **What**: `init_database()` (from `src/ingestion_layer/database/db.py`) calls:
  - `Base.metadata.create_all(bind=engine)` — creates tables if not exist.
  - `run_migrations("ecogen.db")` — adds missing columns to existing tables.

### SQLAlchemy Session Creation
- **Ingestion layer**: `get_database()` in `src/ingestion_layer/database/db.py` (lines 18-23). Uses `SessionLocal` bound to engine; yields session; closes in `finally`.
- **Analytical engine**: `get_database()` in `src/analytical_engine/database/db.py` (lines 33-42). Uses `_SessionLocal` bound to engine; yields session; closes in `finally`.
- **Both engines point to the same `ecogen.db` file** but use separate SQLAlchemy engine/session factory objects.

### FastAPI Startup Events
- Only `src/ingestion_layer/main.py` has `@app.on_event("startup")` (line 21).
- `src/analytical_engine/main.py` has **no startup event**.

### Configuration Loading
- `load_dotenv()` in `main.py` line 26 loads `.env` variables.
- No other explicit config loading found in source code.

### Policy Initialization
- Policy is loaded **per-request** via `get_company_policy()` FastAPI dependency (`src/policy_filter/policy.py` lines 131-141).
- No global policy initialization at startup.

### Model Loading
- Optimization Layer models are loaded **on-demand** when `route()` is called (via `load_classifier()`, `load_predictor()`, `load_forecaster()`).
- No model loading at application startup.

---

## 4. Execution Flow (Chronological)

1. **Developer runs**: `uv run uvicorn main:root_app --reload --port 8000`
2. **Uvicorn imports** `main.py` as module.
3. **`load_dotenv()`** loads `.env` (line 26).
4. **`BASE_DIR` / `STATIC_DIR`** resolved (lines 28-29).
5. **Import `src.ingestion_layer.main`** → creates `app` instance; registers routes; defines `on_startup` handler.
6. **Import `src.analytical_engine.main`** → creates `app` instance; registers routes.
7. **`root_app = FastAPI(...)`** created (line 35).
8. **CORS middleware** added (lines 49-55).
9. **Root routes** registered: `/dashboard` (line 79), `/` (line 85).
10. **Mounting**: `/static` (line 99), `/ingest` (line 100), `/analytics` (line 101).
11. **Uvicorn starts ASGI server** on port 8000.
12. **On first request to `/ingest/*`**: FastAPI triggers `on_startup` → `init_database()` → creates tables + runs migrations.
13. **Application ready** to receive requests.

---

## 5. File Relationships

| File | Responsibility | Imported By | Imports From |
| :--- | :--- | :--- | :--- |
| `main.py` | Root FastAPI app; mounts layers | `uvicorn` (entry point) | `src.ingestion_layer.main`, `src.analytical_engine.main`, `dotenv`, `fastapi`, `starlette` |
| `src/ingestion_layer/main.py` | Ingestion API; DB init on startup | `main.py` (line 31) | `collectors/*`, `database/db.py`, `models/model.py`, `schemas/schema.py` |
| `src/ingestion_layer/database/db.py` | Engine, session, init_database | `src/ingestion_layer/main.py` | `models/model.py` (Base), `migrate.py` |
| `src/analytical_engine/main.py` | Analytics API; energy/carbon compute | `main.py` (line 32) | `ingestion_layer/models/model.py`, `calculators/*`, `database/db.py`, `policy_filter/policy.py` |
| `src/policy_filter/policy.py` | Policy loading, filtering, gating | `src/analytical_engine/main.py` | `ingestion_layer/models/model.py` |
| `src/optimization_layer/train_all.py` | ML training orchestration | CLI (`__main__`) | `common/data.py`, `common/splits.py`, `classifier/train.py`, `predictor/train.py`, `forecaster/train.py` |
| `src/optimization_layer/evaluate_all.py` | ML evaluation + report | CLI (`__main__`) | `common/data.py`, `common/splits.py`, `classifier/evaluate.py`, `predictor/evaluate.py`, `forecaster/evaluate.py` |

---

## 6. Architecture Diagram

```mermaid
graph TD
    A["python main.py or uvicorn main:root_app"]:::entry
    A --> B["Load .env (line 26)"]:::init
    B --> C["Import src.ingestion_layer.main"]:::import
    B --> D["Import src.analytical_engine.main"]:::import
    C --> E["Create ingestion_app FastAPI instance"]:::app
    D --> F["Create analytics_app FastAPI instance"]:::app
    E --> G["root_app = FastAPI()"]:::app
    F --> G
    G --> H["Add CORS middleware"]:::middleware
    H --> I["Register root routes: /, /dashboard"]:::route
    I --> J["Mount /static, /ingest, /analytics"]:::mount
    J --> K["Uvicorn starts ASGI server on port 8000"]:::server

    K --> L["First request to /ingest/* triggers on_startup"]:::startup
    L --> M["init_database() → create_all + migrate"]:::db

    subgraph STANDALONE["Standalone Scripts (NOT mounted)"]
        direction TB
        N["train_all.py (ML training)"]:::standalone
        O["evaluate_all.py (ML evaluation)"]:::standalone
        P["demo_route.py (demo)"]:::standalone
    end

    classDef entry fill:#f9f,stroke:#333,stroke-width:2px
    classDef init fill:#bbf,stroke:#333
    classDef import fill:#fbf,stroke:#333
    classDef app fill:#bfb,stroke:#333
    classDef middleware fill:#ffb,stroke:#333
    classDef route fill:#bff,stroke:#333
    classDef mount fill:#fbb,stroke:#333
    classDef server fill:#9f9,stroke:#333
    classDef startup fill:#f99,stroke:#333
    classDef db fill:#ddd,stroke:#333
    classDef standalone fill:#ccc,stroke:#333,stroke-dasharray:5 5
```

---

## 7. Learning Explanation

### What FastAPI does in this project
FastAPI is a web framework that lets us define HTTP endpoints (routes) as Python functions. When someone sends an HTTP request to a URL, FastAPI calls the matching function and returns the result as JSON.

### What an application instance means
`app = FastAPI(...)` creates an application object that holds all your routes, middleware, and configuration. In EcoGen-AI, there are THREE separate FastAPI app instances:
1. `root_app` in `main.py` — the main entry point.
2. `ingestion_app` in `src/ingestion_layer/main.py` — handles data ingestion.
3. `analytics_app` in `src/analytical_engine/main.py` — handles analytics.

### What mounting means
`root_app.mount("/ingest", ingestion_app)` means: "Any request to `/ingest/*` should be forwarded to the `ingestion_app`." This is how separate FastAPI apps are combined under one server.

### What happens when the server starts
1. Uvicorn loads `main.py`.
2. All imports execute (creating app instances).
3. `root_app` is assembled with middleware, routes, and mounts.
4. Uvicorn starts listening on port 8000.
5. When the first request hits `/ingest/*`, the ingestion app's startup event fires, creating DB tables.

### Difference between running `main.py` and `train_all.py`
- **`main.py`**: Starts a web server (Uvicorn) that listens for HTTP requests. It serves the API.
- **`train_all.py`**: Runs a batch script that trains ML models and saves `.joblib` files. It does NOT start a web server.

---

## 8. Verification Notes

- **STATICALLY VERIFIED**: All findings above are based on direct source-code inspection of `main.py`, `src/ingestion_layer/main.py`, `src/analytical_engine/main.py`, `src/ingestion_layer/database/db.py`, `src/analytical_engine/database/db.py`, `src/optimization_layer/train_all.py`, and `src/optimization_layer/evaluate_all.py`.
- **UNVERIFIED**: Whether the application actually starts successfully (no runtime execution performed).
- **UNVERIFIED**: Whether `init_database()` correctly creates tables on first request (source code shows the call but execution not tested).

---

## 9. Ten Questions for Team Study

1. What are the three FastAPI application instances in EcoGen-AI, and where are they created?
2. Which URL prefixes are mounted by the root application in `main.py`?
3. What happens when the first request is made to `/ingest/*`?
4. Is the Optimization Layer mounted by the root application? Why or why not?
5. What is the difference between running `main.py` and `train_all.py`?
6. How does the ingestion layer initialize its database?
7. Do the ingestion and analytical layers share the same database file?
8. What CORS configuration is applied, and why?
9. What happens if a request is made to `/` with `Accept: text/html`?
10. What is the purpose of `@app.on_event("startup")` in the ingestion layer?

---

## 10. Summary

The EcoGen-AI application startup is straightforward: `main.py` creates a root FastAPI app, imports and mounts two sub-apps (ingestion and analytics), and starts Uvicorn. Database initialization is deferred to the first ingestion request. The Optimization Layer is completely separate and runs as a standalone script. No runtime verification was performed.