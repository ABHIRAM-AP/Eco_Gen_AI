"""
Policy Filter Layer — Between Layer 1 (Ingestion) and Layer 2 (Analytical Engine)
---------------------------------------------------------------------------------
Loads per-company JSON policy profiles from `<project_root>/policies/` and
enforces row filtering, column projection (via SQLAlchemy `load_only`),
field masking, method overrides, and output/calculation gating.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterable, Optional

from fastapi import Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import inspect as sa_inspect, or_
from sqlalchemy.orm import Session, load_only

from ..ingestion_layer.models.model import InferenceEvent

# Project root is two levels above `src/policy_filter/`
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
POLICY_DIR = PROJECT_ROOT / "policies"

_VALID_POLICY_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")

_ALL_EVENT_FIELDS = (
    "id",
    "model_name",
    "task_type",
    "tokens_in",
    "tokens_out",
    "runtime_sec",
    "power_draw_watts",
    "carbon_intensity",
    "region",
    "provider",
    "pue",
    "gpu_model",
    "num_gpus_used",
    "batch_size",
    "cost_usd",
    "department",
    "use_case",
    "param_count_b",
    "active_param_count_b",
    "timestamp",
)


# ---------------------------------------------------------------------------
# Pydantic Policy Models
# ---------------------------------------------------------------------------

class RowFilters(BaseModel):
    departments: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    providers: list[str] = Field(default_factory=list)
    regions: list[str] = Field(default_factory=list)
    task_types: list[str] = Field(default_factory=list)

    exclude_departments: list[str] = Field(default_factory=list)
    exclude_models: list[str] = Field(default_factory=list)
    exclude_providers: list[str] = Field(default_factory=list)
    exclude_regions: list[str] = Field(default_factory=list)
    exclude_task_types: list[str] = Field(default_factory=list)


class Outputs(BaseModel):
    energy: bool = True
    scope2: bool = True
    scope3: bool = True
    summary: bool = True
    benchmarks: bool = True
    by_model: bool = True
    by_provider: bool = True
    by_department: bool = True
    carbon_trend: bool = True
    simulate: bool = True


class Flags(BaseModel):
    enable_idle_baseline: bool = True
    enable_token_efficiency: bool = True
    enable_cost_tracking: bool = True


class Methods(BaseModel):
    allow_tier2: bool = True
    pue_override: Optional[float] = None
    carbon_intensity_override: Optional[float] = None


class Policy(BaseModel):
    name: str = "default"
    row_filters: RowFilters = Field(default_factory=RowFilters)
    mask_fields: list[str] = Field(default_factory=list)
    outputs: Outputs = Field(default_factory=Outputs)
    flags: Flags = Field(default_factory=Flags)
    methods: Methods = Field(default_factory=Methods)
    department_carbon_budget_gco2eq: dict[str, float] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Policy Loading & FastAPI Dependencies
# ---------------------------------------------------------------------------

def load_policy(name: str = "default") -> Policy:
    """Load a policy profile from `policies/<name>.json`."""
    if not _VALID_POLICY_NAME_RE.match(name):
        raise HTTPException(
            status_code=400,
            detail="Invalid policy name. Only alphanumeric characters, '_', and '-' are allowed.",
        )

    policy_path = POLICY_DIR / f"{name}.json"
    if not policy_path.exists():
        if name == "default":
            return Policy()
        raise HTTPException(status_code=404, detail=f"Policy '{name}' not found.")

    with policy_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return Policy(**data)


def get_company_policy(
    x_company_id: Optional[str] = Header(None, alias="X-Company-ID"),
    company_id: Optional[str] = Query(None),
    profile: Optional[str] = Query(None),
) -> Policy:
    """
    FastAPI dependency resolving the active policy in priority order:
    X-Company-ID header -> ?company_id -> ?profile -> 'default'.
    """
    selected = x_company_id or company_id or profile or "default"
    return load_policy(selected)


def require_output(policy: Policy, key: str) -> None:
    """Raise HTTP 403 if the requested output key is disabled by the policy."""
    if not getattr(policy.outputs, key, True):
        raise HTTPException(
            status_code=403,
            detail=f"Output '{key}' is disabled by policy '{policy.name}'.",
        )


# ---------------------------------------------------------------------------
# Query Builder (Row Filtering + Column Projection)
# ---------------------------------------------------------------------------

def _required_columns(policy: Policy) -> list[Any]:
    """Determine the minimal set of InferenceEvent columns needed for this policy."""
    cols: set[str] = {"id", "model_name", "timestamp", "runtime_sec"}

    # Metadata columns used by analytics & group-by endpoints
    cols.update({"task_type", "provider", "department", "use_case", "region"})

    if (
        policy.outputs.energy
        or policy.outputs.scope2
        or policy.outputs.scope3
        or policy.outputs.summary
        or policy.outputs.benchmarks
        or policy.outputs.by_model
        or policy.outputs.by_provider
        or policy.outputs.by_department
        or policy.outputs.carbon_trend
        or policy.outputs.simulate
    ):
        cols.update({"power_draw_watts", "pue", "num_gpus_used", "batch_size"})

    if policy.methods.allow_tier2:
        cols.update({"active_param_count_b", "param_count_b", "tokens_in", "tokens_out", "gpu_model"})

    if policy.outputs.scope2 or policy.outputs.carbon_trend or policy.outputs.simulate:
        cols.add("carbon_intensity")

    if policy.outputs.scope3 or policy.outputs.simulate:
        cols.add("gpu_model")

    if policy.flags.enable_token_efficiency:
        cols.update({"tokens_in", "tokens_out"})

    if policy.flags.enable_cost_tracking:
        cols.add("cost_usd")

    return [getattr(InferenceEvent, c) for c in sorted(cols) if hasattr(InferenceEvent, c)]


def build_filtered_event_query(
    db: Session,
    policy: Policy,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    user_id: Optional[int] = None,
):
    """
    Build a SQLAlchemy query on InferenceEvent with include/exclude row filters,
    optional date bounds, optional user_id filter, and `load_only` column projection.
    """
    if user_id is not None and not hasattr(InferenceEvent, "user_id"):
        from ..users import models as _user_models  # noqa: F401

    query = db.query(InferenceEvent).options(load_only(*_required_columns(policy)))

    rf = policy.row_filters
    filter_pairs = [
        (InferenceEvent.department, rf.departments, rf.exclude_departments),
        (InferenceEvent.model_name, rf.models, rf.exclude_models),
        (InferenceEvent.provider, rf.providers, rf.exclude_providers),
        (InferenceEvent.region, rf.regions, rf.exclude_regions),
        (InferenceEvent.task_type, rf.task_types, rf.exclude_task_types),
    ]

    for col, include_vals, exclude_vals in filter_pairs:
        if include_vals:
            query = query.filter(col.in_(include_vals))
        if exclude_vals:
            # Exclude always wins; preserve NULLs unless explicitly included above
            query = query.filter(or_(col.is_(None), col.notin_(exclude_vals)))

    if start is not None:
        query = query.filter(InferenceEvent.timestamp >= start)
    if end is not None:
        query = query.filter(InferenceEvent.timestamp <= end)
    if user_id is not None:
        query = query.filter(InferenceEvent.user_id == user_id)

    return query.order_by(InferenceEvent.timestamp.asc())


# ---------------------------------------------------------------------------
# In-Memory Event Filtering & Masking (No Lazy Loads, No DB Mutation)
# ---------------------------------------------------------------------------

def _passes_row_filters(data: dict[str, Any], rf: RowFilters) -> bool:
    checks = [
        (data.get("department"), rf.departments, rf.exclude_departments),
        (data.get("model_name"), rf.models, rf.exclude_models),
        (data.get("provider"), rf.providers, rf.exclude_providers),
        (data.get("region"), rf.regions, rf.exclude_regions),
        (data.get("task_type"), rf.task_types, rf.exclude_task_types),
    ]
    for val, inc, exc in checks:
        if exc and val in exc:
            return False
        if inc and val not in inc:
            return False
    return True


def _extract_loaded_fields(event: Any) -> dict[str, Any]:
    """
    Read already-loaded attributes from an ORM instance (or SimpleNamespace)
    without triggering SQLAlchemy lazy loads on deferred columns.
    """
    if isinstance(event, SimpleNamespace):
        return {k: getattr(event, k, None) for k in _ALL_EVENT_FIELDS}

    insp = sa_inspect(event)
    unloaded = insp.unloaded
    raw_dict = event.__dict__
    return {
        field: (None if field in unloaded else raw_dict.get(field))
        for field in _ALL_EVENT_FIELDS
    }


def filter_events(events: Iterable[Any], policy: Policy) -> list[SimpleNamespace]:
    """
    Return transient SimpleNamespace copies of `events` after applying:
    - row_filters (include/exclude, exclude wins)
    - allow_tier2 check (drop events with no power_draw_watts when False)
    - mask_fields (set masked attributes to None)
    - pue_override and carbon_intensity_override
    """
    rf = policy.row_filters
    masked = set(policy.mask_fields)
    result: list[SimpleNamespace] = []

    for ev in events:
        data = _extract_loaded_fields(ev)

        if not _passes_row_filters(data, rf):
            continue

        if not policy.methods.allow_tier2 and data.get("power_draw_watts") is None:
            continue

        for field in masked:
            if field in data:
                data[field] = None

        if policy.methods.pue_override is not None:
            data["pue"] = policy.methods.pue_override

        if policy.methods.carbon_intensity_override is not None:
            data["carbon_intensity"] = policy.methods.carbon_intensity_override

        result.append(SimpleNamespace(**data))

    return result

