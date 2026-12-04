"""Conversion of the environment state into symbolic facts (perception layer).

Only *observations* are produced here (origin = ``perception``). Interpretations
such as ``LowBloodPressure``, ``HighRisk`` or ``RequiresICU`` are deliberately
absent: they must be derived by the reasoning engine (Block 2).

Predicate vocabulary (follows the project statement):

========================  =============================================
Predicate                 Meaning
========================  =============================================
Patient(p)                p is a patient
Age(p, a)                 age in years
HeartRate(p, v)           beats/min (latest record)
SystolicBP(p, v)          mmHg (latest record)
OxygenSaturation(p, v)    % (latest record)
Temperature(p, v)         degrees Celsius (latest record)
RespiratoryRate(p, v)     breaths/min (latest record)
HasSymptom(p, s)          s in {ChestPain, ShortnessOfBreath, ...}
PatientWaiting(p)         status = waiting
UnderTreatment(p)         status = under_treatment
InICU(p)                  status = in_icu
WaitingTime(p, w)         ticks since arrival
Doctor(d), Nurse(n)       staff
Specialty(d, s)           s in {General, Cardiology, ...}
Bed(b), Type(b, t)        t in {ER, ICU}
ExamRoom(r)               examination room
Equipment(e), Type(e, t)  t in {Monitor}
Available(r)              operational and not assigned
OutOfService(r)           not operational
Assigned(p, r)            r is committed to p
========================  =============================================
"""

from __future__ import annotations

from emergency_agent.contracts import (
    FactOrigin,
    FactRecord,
    HospitalState,
    PatientStatus,
    Resource,
    ResourceKind,
    to_symbol,
)

_STATUS_PREDICATE: dict[PatientStatus, str | None] = {
    PatientStatus.WAITING: "PatientWaiting",
    PatientStatus.UNDER_TREATMENT: "UnderTreatment",
    PatientStatus.IN_ICU: "InICU",
    PatientStatus.DISCHARGED: None,
}


def _fact(predicate: str, *args: str | int | float) -> FactRecord:
    return FactRecord(predicate=predicate, args=tuple(args), origin=FactOrigin.PERCEPTION)


def _number(value: float) -> int | float:
    """Keep integers as int so facts read ``HeartRate(P1,125)`` rather than ``125.0``."""
    return int(value) if float(value).is_integer() else round(float(value), 1)


def resource_type_facts(res: Resource) -> list[FactRecord]:
    """Type facts of one resource (``Doctor(D1)``, ``Bed(ICU1)``, ``Type(ICU1,ICU)`` ...)."""
    kind = res.kind
    if kind == ResourceKind.DOCTOR:
        assert res.specialty is not None
        return [_fact("Doctor", res.id), _fact("Specialty", res.id, to_symbol(res.specialty.value))]
    if kind == ResourceKind.NURSE:
        return [_fact("Nurse", res.id)]
    if kind == ResourceKind.ER_BED:
        return [_fact("Bed", res.id), _fact("Type", res.id, "ER")]
    if kind == ResourceKind.ICU_BED:
        return [_fact("Bed", res.id), _fact("Type", res.id, "ICU")]
    if kind == ResourceKind.EXAM_ROOM:
        return [_fact("ExamRoom", res.id)]
    if kind == ResourceKind.MONITOR:
        return [_fact("Equipment", res.id), _fact("Type", res.id, "Monitor")]
    raise ValueError(f"unknown resource kind {kind}")  # pragma: no cover


def state_to_facts(state: HospitalState) -> list[FactRecord]:
    """Translate the full environment state into perception facts (deterministic order)."""
    facts: list[FactRecord] = []
    for p in state.patients:
        if p.status == PatientStatus.DISCHARGED:
            continue
        v = p.vitals
        facts += [
            _fact("Patient", p.id),
            _fact("Age", p.id, p.age),
            _fact("HeartRate", p.id, _number(v.heart_rate)),
            _fact("SystolicBP", p.id, _number(v.systolic_bp)),
            _fact("OxygenSaturation", p.id, _number(v.spo2)),
            _fact("Temperature", p.id, _number(v.temperature)),
            _fact("RespiratoryRate", p.id, _number(v.respiratory_rate)),
            _fact("WaitingTime", p.id, state.time - p.arrival_time),
        ]
        facts += [_fact("HasSymptom", p.id, to_symbol(s.value)) for s in p.symptoms]
        status_pred = _STATUS_PREDICATE[p.status]
        if status_pred:
            facts.append(_fact(status_pred, p.id))
    for r in state.resources:
        facts += resource_type_facts(r)
        if not r.operational:
            facts.append(_fact("OutOfService", r.id))
        elif state.is_available(r.id):
            facts.append(_fact("Available", r.id))
    facts += [_fact("Assigned", a.patient_id, a.resource_id) for a in state.assignments]
    return facts
