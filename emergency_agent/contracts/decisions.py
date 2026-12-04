"""Outputs of the learning, search and planning components, and the agent trace."""

from __future__ import annotations

import math
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .domain import Identifier
from .events import Event
from .reasoning import FactRecord, Requirement
from .enums import FactOrigin, RiskLevel

Probability = Annotated[float, Field(ge=0.0, le=1.0)]


class Prediction(BaseModel):
    """Risk prediction of the ML or DL component; becomes ``ML_Risk`` / ``DL_Risk`` in the KB."""

    model_config = ConfigDict(extra="forbid")

    patient_id: Identifier
    source: Literal["ML", "DL"]
    risk: RiskLevel
    probability: Probability
    probabilities: dict[RiskLevel, Probability]
    model_version: str

    @model_validator(mode="after")
    def _check_distribution(self) -> "Prediction":
        total = sum(self.probabilities.values())
        if not math.isclose(total, 1.0, abs_tol=1e-3):
            raise ValueError(f"class probabilities must sum to 1 (got {total:.4f})")
        if not math.isclose(self.probabilities.get(self.risk, -1.0), self.probability, abs_tol=1e-6):
            raise ValueError("probability must equal probabilities[risk]")
        return self

    def to_fact(self) -> FactRecord:
        """KB representation, e.g. ``DL_Risk(P1, Critical, 0.91)``."""
        return FactRecord(
            predicate=f"{self.source}_Risk",
            args=(self.patient_id, self.risk.value, round(self.probability, 2)),
            origin=FactOrigin.ML if self.source == "ML" else FactOrigin.DL,
        )


class SearchStats(BaseModel):
    """Measured cost of a search run (reported in experiments)."""

    model_config = ConfigDict(extra="forbid")

    expanded: int = 0
    generated: int = 0
    max_frontier: int = 0
    time_ms: float = 0.0


class Allocation(BaseModel):
    """Resource configuration selected by Search.

    ``deferred`` lists patients with at least one unmet need, ``degraded`` the
    patients whose ICU need is met by a substitute (ER bed, with a monitor if one is free);
    ``violations`` explains both in plain words.
    """

    model_config = ConfigDict(extra="forbid")

    algorithm: Literal["ucs", "astar", "greedy"]
    assignments: dict[Identifier, list[Identifier]] = Field(default_factory=dict)
    deferred: list[Identifier] = Field(default_factory=list)
    degraded: list[Identifier] = Field(default_factory=list, description="patients whose ICU need is met by a substitute")
    cost: float = 0.0
    violations: list[str] = Field(default_factory=list)
    stats: SearchStats = Field(default_factory=SearchStats)


class PlanStep(BaseModel):
    """A grounded STRIPS action with its preconditions and effects."""

    model_config = ConfigDict(extra="forbid")

    action: str
    args: list[Identifier]
    preconditions: list[str] = Field(default_factory=list)
    add_effects: list[str] = Field(default_factory=list)
    del_effects: list[str] = Field(default_factory=list)

    def __str__(self) -> str:
        return f"{self.action}({','.join(self.args)})"


class Plan(BaseModel):
    """Ordered sequence of actions produced by the planner."""

    model_config = ConfigDict(extra="forbid")

    steps: list[PlanStep] = Field(default_factory=list)
    goal: list[str] = Field(default_factory=list)
    valid: bool = False
    nodes_expanded: int = 0


class DecisionTrace(BaseModel):
    """Everything the agent did in one deliberation cycle (for UI, logs and report)."""

    model_config = ConfigDict(extra="forbid")

    cycle: int
    time: int
    trigger: Event | None = None
    predictions: list[Prediction] = Field(default_factory=list)
    new_facts: list[FactRecord] = Field(default_factory=list)
    inference_trace: list[str] = Field(default_factory=list)
    requirements: list[Requirement] = Field(default_factory=list)
    allocation: Allocation | None = None
    plan: Plan | None = None
    proofs: dict[str, list[str]] = Field(default_factory=dict, description="resolution traces of key queries")
    replan_reason: str | None = None
