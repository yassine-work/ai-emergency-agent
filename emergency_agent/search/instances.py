"""Random allocation instances for tests and the UCS / A* / greedy experiment.

Needs follow the same dominance policy as ``logic.requirements``:
Critical -> ICU bed + doctor (cardiology half of the time) + nurse;
High -> ER bed + doctor + nurse + monitor; Medium -> ER bed + doctor;
Low -> exam room. Resources are scaled below demand to create scarcity.
"""

from __future__ import annotations

import numpy as np

from emergency_agent.contracts import (
    HospitalState,
    Patient,
    Requirement,
    Resource,
    ResourceKind,
    ResourceNeed,
    RiskLevel,
    Specialty,
    VitalsRecord,
)

_NEEDS: dict[RiskLevel, list[ResourceKind]] = {
    RiskLevel.CRITICAL: [ResourceKind.ICU_BED, ResourceKind.DOCTOR, ResourceKind.NURSE],
    RiskLevel.HIGH: [ResourceKind.ER_BED, ResourceKind.DOCTOR, ResourceKind.NURSE, ResourceKind.MONITOR],
    RiskLevel.MEDIUM: [ResourceKind.ER_BED, ResourceKind.DOCTOR],
    RiskLevel.LOW: [ResourceKind.EXAM_ROOM],
}


def random_instance(n_patients: int, seed: int, scarcity: float = 0.7) -> tuple[HospitalState, list[Requirement]]:
    """A random hospital state with ``n_patients`` and resources ≈ ``scarcity`` × demand."""
    rng = np.random.default_rng(seed)
    order = RiskLevel.ordered()
    levels = [order[i] for i in rng.choice(4, size=n_patients, p=[0.35, 0.3, 0.2, 0.15])]
    vit = VitalsRecord(t=1, heart_rate=80, systolic_bp=120, spo2=97, temperature=37, respiratory_rate=16)
    patients, reqs, demand = [], [], {k: 0 for k in ResourceKind}
    for i, lvl in enumerate(levels, start=1):
        pid = f"P{i}"
        patients.append(Patient(id=pid, age=int(rng.integers(20, 90)), arrival_time=int(rng.integers(0, 5)),
                                vitals_history=[vit]))
        needs = []
        for kind in _NEEDS[lvl]:
            spec = Specialty.CARDIOLOGY if kind == ResourceKind.DOCTOR and lvl == RiskLevel.CRITICAL \
                and rng.random() < 0.5 else None
            needs.append(ResourceNeed(kind=kind, specialty=spec))
            demand[kind] += 1
        reqs.append(Requirement(patient_id=pid, priority=lvl, needs=needs))
    resources: list[Resource] = []
    for kind, d in demand.items():
        count = max(1, int(round(d * scarcity)))
        for j in range(1, count + 1):
            spec = None
            if kind == ResourceKind.DOCTOR:
                spec = Specialty.CARDIOLOGY if j % 3 == 1 else Specialty.GENERAL
            resources.append(Resource(id=f"{kind.value.upper().replace('_', '')}{j}", kind=kind, specialty=spec))
    return HospitalState(time=5, patients=patients, resources=resources), reqs
