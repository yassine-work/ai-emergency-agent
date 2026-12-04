"""Serializable facts and the resource requirements derived by reasoning.

``FactRecord`` is the *exchange* format (JSON, UI, traces). The logic package
has its own internal term representation; conversion happens at its boundary.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from .domain import Identifier
from .enums import FactOrigin, ResourceKind, RiskLevel, Specialty

Atom = str | int | float


class FactRecord(BaseModel):
    """A ground fact such as ``HasSymptom(P1, ChestPain)``."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    predicate: Annotated[str, Field(pattern=r"^[A-Z][A-Za-z0-9_]*$")]
    args: tuple[Atom, ...] = ()
    origin: FactOrigin = FactOrigin.PERCEPTION
    rule_id: str | None = Field(default=None, description="rule that derived the fact, if any")

    def __str__(self) -> str:
        return f"{self.predicate}({','.join(str(a) for a in self.args)})"


class ResourceNeed(BaseModel):
    """One resource a patient needs; ``specialty`` only constrains doctors."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ResourceKind
    specialty: Specialty | None = None


class Requirement(BaseModel):
    """Resource requirements of one patient, as concluded by the reasoning engine.

    ``justification`` lists the KB facts that support the requirement so the
    decision stays explainable end to end.
    """

    model_config = ConfigDict(extra="forbid")

    patient_id: Identifier
    priority: RiskLevel
    needs: list[ResourceNeed] = Field(default_factory=list)
    justification: list[str] = Field(default_factory=list)
