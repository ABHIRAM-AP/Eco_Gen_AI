"""
Routing policy constraints.

Reads a company/policy id from `policies/<name>.json` (the existing Layer 2
policy format) and exposes the routing constraints it implies:
- excluded models / regions / providers (never chosen)
- minimum model size for complex prompts (min_params_b)
- optional max latency / max cost / max carbon budgets

The existing policy files carry row_filters (exclude_models, exclude_regions,
exclude_providers) and methods; when a routing-specific key is absent, the
router uses safe defaults. This keeps Layers 1/2 behavior intact.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..config import PROJECT_ROOT

POLICY_DIR = PROJECT_ROOT / "policies"
_VALID_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


@dataclass
class RoutingPolicy:
    """Resolved routing constraints for a company/policy."""

    name: str = "default"
    # Include filters: if non-empty, only these values are allowed.
    allowed_models: list[str] = field(default_factory=list)
    allowed_regions: list[str] = field(default_factory=list)
    allowed_providers: list[str] = field(default_factory=list)
    allowed_departments: list[str] = field(default_factory=list)
    # Exclusion filters: exclude always wins.
    excluded_models: list[str] = field(default_factory=list)
    excluded_regions: list[str] = field(default_factory=list)
    excluded_providers: list[str] = field(default_factory=list)
    excluded_departments: list[str] = field(default_factory=list)
    min_params_b_complex: float = 0.0  # min param count for complex prompts
    max_latency_sec: Optional[float] = None
    max_cost_usd: Optional[float] = None
    max_carbon_gco2eq: Optional[float] = None
    department_budget_gco2eq: dict[str, float] = field(default_factory=dict)

    def model_allowed(self, model_name: str, provider: str) -> bool:
        if model_name in self.excluded_models:
            return False
        if self.allowed_models and model_name not in self.allowed_models:
            return False
        if provider in self.excluded_providers:
            return False
        if self.allowed_providers and provider not in self.allowed_providers:
            return False
        return True

    def region_allowed(self, region: str) -> bool:
        if region in self.excluded_regions:
            return False
        if self.allowed_regions and region not in self.allowed_regions:
            return False
        return True

    def department_allowed(self, department: str) -> bool:
        if department in self.excluded_departments:
            return False
        if self.allowed_departments and department not in self.allowed_departments:
            return False
        return True


def load_routing_policy(name: str = "default") -> RoutingPolicy:
    """Load routing constraints from `policies/<name>.json`."""
    if not _VALID_NAME_RE.match(name):
        raise ValueError(f"Invalid policy name: {name!r}")

    path = POLICY_DIR / f"{name}.json"
    if not path.exists():
        if name == "default":
            return RoutingPolicy(name="default")
        raise FileNotFoundError(f"Policy '{name}' not found in {POLICY_DIR}")

    data = json.loads(path.read_text(encoding="utf-8"))

    rf = data.get("row_filters", {})
    methods = data.get("methods", {})

    return RoutingPolicy(
        name=data.get("name", name),
        allowed_models=list(rf.get("models", [])),
        allowed_regions=list(rf.get("regions", [])),
        allowed_providers=list(rf.get("providers", [])),
        allowed_departments=list(rf.get("departments", [])),
        excluded_models=list(rf.get("exclude_models", [])),
        excluded_regions=list(rf.get("exclude_regions", [])),
        excluded_providers=list(rf.get("exclude_providers", [])),
        excluded_departments=list(rf.get("exclude_departments", [])),
        min_params_b_complex=float(methods.get("min_params_b_complex", 0.0)),
        max_latency_sec=methods.get("max_latency_sec"),
        max_cost_usd=methods.get("max_cost_usd"),
        max_carbon_gco2eq=methods.get("max_carbon_gco2eq"),
        department_budget_gco2eq=data.get("department_carbon_budget_gco2eq", {}),
    )
