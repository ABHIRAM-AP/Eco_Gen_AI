# Phase 2, Section 4 — Database Architecture

## 1. Database Overview

**Database:** `ecogen.db` (SQLite) — located at project root.
**ORM:** SQLAlchemy (declarative base, session management).
**Purpose:** Shared persistence layer for Layers 1 (Ingestion) and 2 (Analytical Engine).
**Access rule:** Never write directly to ecogen.db; use the application endpoints or copy for tests (per CLAUDE.md).

---

## 2. Database Tables

### Table 1: `inference_events`

**ORM Model:** `InferenceEvent` — `src/ingestion_layer/models/model.py:10`
**Purpose:** Store individual AI inference event records.

| Column | Type | Nullable | Default | Description |
|---|---|---|---|---|
| id | Integer | No | PK | Primary key |
| model_name | String | No | | AI model name |
| task_type | String | Yes | None | Type of task (chat, summarization, etc.) |
| tokens_in | Integer | Yes | 0 | Input token count |
| tokens_out | Integer | Yes | 0 | Output token count |
| runtime_sec | Float | Yes | None | Wall-clock inference duration |
| power_draw_watts | Float | Yes | None | Measured GPU/CPU power draw |
| carbon_intensity | Float | Yes | None | gCO2eq/kWh for region |
| region | String | Yes | None | Geographic region |
| provider | String | Yes | None | Model provider (gemini, ollama, etc.) |
| pue | Float | Yes | 1.2 | Power Usage Effectiveness |
| gpu_model | String | Yes | None | GPU model name |
| num_gpus_used | Integer | Yes | 1 | Number of GPUs |
| batch_size | Integer | Yes | 1 | Batch size |
| cost_usd | Float | Yes | None | Cost in USD |
| department | String | Yes | None | Department/cost center |
| use_case | String | Yes | None | Use case description |
| param_count_b | Float | Yes | None | Model parameters in billions |
| active_param_count_b | Float | Yes | None | Active parameters in billions |
| timestamp | DateTime | Yes | utcnow | Event timestamp |

---

### Table 2: `hardware_snapshots`

**ORM Model:** `HardwareSnapshot` — `src/ingestion_layer/models/model.py:35`
**Purpose:** Store hardware telemetry snapshots for idle power baseline and GPU utilization.

| Column | Type | Nullable | Default | Description |
|---|---|---|---|---|
| id | Integer | No | PK | Primary key |
| device_id | String | Yes | None | Device identifier |
| power_draw_watts | Float | Yes | None | Measured power draw |
| gpu_util_pct | Float | Yes | None | GPU utilization percentage |
| temp_c | Float | Yes | None | Temperature in Celsius |
| idle_power_baseline_w | Float | Yes | None | Idle power baseline |
| hardware_install_date | DateTime | Yes | None | GPU hardware install date |
| timestamp | DateTime | Yes | utcnow | Snapshot timestamp |

---

## 3. Database Model vs API Schema vs Session

| Concept | File | Purpose | Example |
|---|---|---|---|
| **Database Model** | `src/ingestion_layer/models/model.py` | SQLAlchemy ORM — maps Python class to DB table | `InferenceEvent`, `HardwareSnapshot` |
| **API Schema** | `src/ingestion_layer/schemas/schema.py` | Pydantic — request/response validation | `EventCreate`, `EventOut` |
| **Database Session** | `src/ingestion_layer/database/db.py` | SQLAlchemy session factory — manages DB connection | `SessionLocal`, `get_database()` |
| **Database Query** | `src/analytical_engine/main.py` | SQLAlchemy query operations — fetch/filter rows | `db.query(InferenceEvent).filter(...)` |
| **Data Persistence** | `src/ingestion_layer/main.py` | Write operations — commit to DB | `db.add()`, `db.commit()`, `db.refresh()` |

---

## 4. Database Initialization

**Function:** `init_database()` — `src/ingestion_layer/database/db.py`
**Trigger:** `@app.on_event("startup")` in `src/ingestion_layer/main.py:21`
**Operations:**
1. `Base.metadata.create_all(bind=engine)` — creates tables if they don't exist
2. `run_migrations("ecogen.db")` — adds missing columns to existing tables

**Session Creation:**
- Ingestion layer: `get_database()` in `src/ingestion_layer/database/db.py` — yields `SessionLocal` session, closes in `finally`
- Analytical engine: `get_database()` in `src/analytical_engine/database/db.py` — yields `_SessionLocal` session, closes in `finally`
- Both use separate SQLAlchemy engine/session factory objects pointing to the same `ecogen.db` file

---

## 5. How Ingestion Writes Data

**Flow:** `log_event()` in `src/ingestion_layer/main.py:28`

1. Client POSTs `EventCreate` JSON
2. `event_dict = event.dict()` — convert Pydantic to dict
3. Apply defaults if None:
   - `pue = 1.2`
   - `num_gpus_used = 1`
   - `batch_size = 1`
   - `param_count_b` from `get_model_param_count(model_name)` if model_name provided
   - `active_param_count_b` from `get_active_param_count()` if param_count_b available
4. `db_event = InferenceEvent(**event_dict)` — create ORM object
5. If `region` provided, `get_carbon_intensity(region)` fetches live carbon intensity
6. `db.add(db_event)` → `db.commit()` → `db.refresh(db_event)` — persist
7. Return `db_event` as `EventOut`

**Hardware write flow:** `log_hardware()` and `log_hardware_auto()` at lines 57-95 — similar pattern with `HardwareSnapshotCreate`/`HardwareSnapshot` models.

---

## 6. How Analytics Retrieves Data

**Flow:** `_load_events()` in `src/analytical_engine/main.py:119`

1. `build_filtered_event_query(db, policy, start, end)` — creates SQLAlchemy query
2. `filter_events()` — applies policy row filters to fetched rows
3. Events are returned as transient masked copies
4. `_build_event_analytics(event, db, policy)` — builds full analytics:
   - `_get_idle_power(event, db)` — queries `HardwareSnapshot` for idle power baseline at or before event timestamp
   - `_get_hardware_install_date(event, db)` — queries `HardwareSnapshot` for install date (Scope 3)
   - `compute_energy(...)` — energy calculation
   - `compute_carbon(...)` — carbon calculation

**Query examples:**
```python
# Fetch events with optional date range
query = db.query(InferenceEvent).filter(...)
if start: query = query.filter(InferenceEvent.timestamp >= start)
if end: query = query.filter(InferenceEvent.timestamp <= end)

# Fetch idle power baseline
snapshot = (
    db.query(HardwareSnapshot)
    .filter(HardwareSnapshot.timestamp <= event.timestamp,
            HardwareSnapshot.idle_power_baseline_w.isnot(None))
    .order_by(HardwareSnapshot.timestamp.desc())
    .first()
)
```

---

## 7. Does Optimization Read Directly from the Database?

**No.** The Optimization Layer does NOT read from `ecogen.db`.

**Evidence:**
- `src/optimization_layer/common/data.py`: "Real events in ecogen.db are never read here and never used for training."
- `load_events()` reads from `Synthetic_Data_Generator/out_full/events.csv`
- `load_prompts()` reads from `Synthetic_Data_Generator/out_full/prompts.csv`
- `load_carbon_series()` reads from `Synthetic_Data_Generator/out_full/carbon_series.csv`

The Optimization Layer trains on synthetic CSV data, not real database events.

---

## 8. How Synthetic Datasets Are Stored and Accessed

**Location:** `Synthetic_Data_Generator/out_full/` (full run) and `out/` (smoke tests)

| File | Content | Accessed By |
|---|---|---|
| `events.csv` | Synthetic inference events | `common/data.py:load_events()` |
| `prompts.csv` | Synthetic prompt text with complexity labels | `common/data.py:load_prompts()` |
| `carbon_series.csv` | Hourly carbon intensity per region | `common/data.py:load_carbon_series()` |

**Access:** All three are loaded via pandas `read_csv` with `parse_dates=["timestamp"]`.

---

## 9. Database Architecture Diagram

```mermaid
flowchart TB
    subgraph "ecogen.db (SQLite)"
        subgraph "Table: inference_events"
            ev1[event_id: PK]
            ev2[model_name, task_type]
            ev3[tokens_in, tokens_out, runtime_sec]
            ev4[power_draw_watts, carbon_intensity]
            ev5[region, provider, pue, gpu_model]
            ev6[num_gpus_used, batch_size, cost_usd]
            ev7[department, use_case, param_count_b]
            ev8[active_param_count_b, timestamp]
        end
        subgraph "Table: hardware_snapshots"
            hw1[snapshot_id: PK]
            hw2[device_id, power_draw_watts]
            hw3[gpu_util_pct, temp_c]
            hw4[idle_power_baseline_w, install_date]
            hw5[timestamp]
        end
    end

    subgraph "Layer 1: Ingestion (writes)"
        IL["log_event() → add/commit/refresh"]:::write
    end
    subgraph "Layer 2: Analytics (reads)"
        AE["db.query(InferenceEvent), db.query(HardwareSnapshot)"]:::read
    end

    IL -->|writes rows| ev1
    AE -->|queries rows| ev1
    AE -->|queries idle_power| hw4

    subgraph "Synthetic Data (separate, CSV only)"
        synth[out_full/events.csv, prompts.csv, carbon_series.csv]:::synth
    end

    classDef write fill:#fbb,stroke:#333
    classDef read fill:#bbf,stroke:#333
    classDef synth fill:#ccc,stroke:#333,stroke-dasharray:5 5

    style IL fill:#fbb
    style AE fill:#bbf
    style synth fill:#ccc
```

---

## 10. Relationship Between Layers and Database

| Layer | Database Access | Operation |
|---|---|---|
| Ingestion Layer | Read + Write | Writes inference events and hardware snapshots |
| Analytical Engine | Read only | Queries events and snapshots for energy/carbon computation |
| Optimization Layer | None | Reads synthetic CSV files, not ecogen.db |
| Frontend | None (indirect) | Accesses data via API endpoints only |

---

## 11. Verification Notes

- **STATICALLY VERIFIED**: ORM models, schemas, initialization flow, read/write patterns traced through source code.
- **UNVERIFIED**: Whether the database actually contains data, whether migrations run correctly (no runtime execution).
- **UNVERIFIED**: Whether `init_database()` creates tables correctly on first request.
- **NOTE**: Both ingestion and analytical layers use separate SQLAlchemy engines pointing to the same `ecogen.db` file — this means concurrent access could be a concern but was not investigated.