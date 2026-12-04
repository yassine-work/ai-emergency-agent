"""Extraction of resource requirements from the reasoning closure (Block 2 -> Block 4).

The logic derives ``Requires*`` facts. Turning them into concrete resource needs
applies a small, documented *dominance policy* that would require negation in
the logic:

* ``RequiresICU`` dominates ``RequiresERBed``: one bed only, the ICU bed.
* An ICU bed has built-in monitoring, so ``RequiresMonitoring`` adds a monitor
  only for patients without ``RequiresICU``.
* A bed (ER or ICU) also serves as the examination place, so
  ``RequiresExamination`` adds an exam room only if no bed is required.
* ``RequiresSpecialist(x,S)`` refines ``RequiresDoctor(x)`` into a doctor of
  specialty S. A plain ``RequiresDoctor`` accepts any doctor.
"""

from __future__ import annotations

from emergency_agent.contracts import Requirement, ResourceKind, ResourceNeed, RiskLevel, Specialty

from .kb import KnowledgeBase
from .terms import Const, atom

_RISK_PREDICATES: list[tuple[str, RiskLevel]] = [
    ("CriticalRisk", RiskLevel.CRITICAL),
    ("HighRisk", RiskLevel.HIGH),
    ("MediumRisk", RiskLevel.MEDIUM),
]

_SPECIALTY_BY_SYMBOL = {s.value.capitalize(): s for s in Specialty}


def patient_priority(kb: KnowledgeBase, patient_id: str) -> tuple[RiskLevel, list[str]]:
    """Highest risk level derived for a patient (Low if none) and its justification."""
    for pred, level in _RISK_PREDICATES:
        fact = atom(pred, patient_id)
        if kb.holds(fact):
            return level, [str(fact)]
    return RiskLevel.LOW, []


def extract_requirements(kb: KnowledgeBase, patient_ids: list[str]) -> list[Requirement]:
    """Build one ``Requirement`` per patient from the current closure of ``kb``."""
    reqs: list[Requirement] = []
    for pid in patient_ids:
        priority, why = patient_priority(kb, pid)

        def has(pred: str) -> bool:
            fact = atom(pred, pid)
            if kb.holds(fact):
                why.append(str(fact))
                return True
            return False

        needs: list[ResourceNeed] = []
        icu = has("RequiresICU")
        er_bed = has("RequiresERBed")
        if icu:
            needs.append(ResourceNeed(kind=ResourceKind.ICU_BED))
        elif er_bed:
            needs.append(ResourceNeed(kind=ResourceKind.ER_BED))
        if has("RequiresExamination") and not (icu or er_bed):
            needs.append(ResourceNeed(kind=ResourceKind.EXAM_ROOM))

        specialty: Specialty | None = None
        for theta in kb.query(f"RequiresSpecialist({pid},s)"):
            symbol = next(iter(theta.values()))
            assert isinstance(symbol, Const)
            specialty = _SPECIALTY_BY_SYMBOL.get(str(symbol.value))
            why.append(f"RequiresSpecialist({pid},{symbol})")
            break
        if has("RequiresDoctor") or specialty is not None:
            needs.append(ResourceNeed(kind=ResourceKind.DOCTOR, specialty=specialty))
        if has("RequiresNurse"):
            needs.append(ResourceNeed(kind=ResourceKind.NURSE))
        if has("RequiresMonitoring") and not icu:
            needs.append(ResourceNeed(kind=ResourceKind.MONITOR))

        reqs.append(Requirement(patient_id=pid, priority=priority, needs=needs, justification=why))
    return reqs
