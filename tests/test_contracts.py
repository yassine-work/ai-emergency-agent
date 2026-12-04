"""Tests of the shared contracts: invariants, validation errors and serialization."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from emergency_agent.contracts import (
    Assignment,
    Event,
    FactOrigin,
    HospitalState,
    Patient,
    Prediction,
    Resource,
    ResourceKind,
    RiskLevel,
    Specialty,
    VitalsRecord,
    to_symbol,
)


def _rec(t: int = 1, **kw: float) -> VitalsRecord:
    base = dict(heart_rate=80, systolic_bp=120, spo2=98, temperature=37.0, respiratory_rate=16)
    base.update(kw)
    return VitalsRecord(t=t, **base)


def test_to_symbol() -> None:
    assert to_symbol("chest_pain") == "ChestPain"
    assert to_symbol("icu_bed") == "IcuBed"


def test_risk_level_ordering() -> None:
    assert [r.rank for r in RiskLevel.ordered()] == [1, 2, 3, 4]


def test_patient_current_vitals_is_last_record() -> None:
    p = Patient(id="P1", age=50, vitals_history=[_rec(1, heart_rate=90), _rec(2, heart_rate=110)])
    assert p.vitals.heart_rate == 110


@pytest.mark.parametrize(
    "kwargs",
    [
        {"vitals_history": []},  # empty history
        {"vitals_history": [_rec(2), _rec(1)]},  # not increasing
        {"age": 150, "vitals_history": [_rec()]},  # implausible age
        {"vitals_history": [_rec()], "unknown_field": 1},  # extra field rejected
    ],
)
def test_patient_rejects_invalid_input(kwargs: dict) -> None:
    data = {"id": "P1", "age": 50, **kwargs}
    with pytest.raises(ValidationError):
        Patient(**data)


def test_vitals_range_validation() -> None:
    with pytest.raises(ValidationError):
        _rec(spo2=120)


def test_doctor_requires_specialty_and_others_forbid_it() -> None:
    with pytest.raises(ValidationError):
        Resource(id="D1", kind=ResourceKind.DOCTOR)
    with pytest.raises(ValidationError):
        Resource(id="ER1", kind=ResourceKind.ER_BED, specialty=Specialty.GENERAL)


def _state(**kw) -> HospitalState:
    return HospitalState(
        patients=[Patient(id="P1", age=50, vitals_history=[_rec()])],
        resources=[Resource(id="ICU1", kind=ResourceKind.ICU_BED), Resource(id="ER1", kind=ResourceKind.ER_BED)],
        **kw,
    )


def test_availability_is_derived_from_operational_and_assignments() -> None:
    s = _state(assignments=[Assignment(patient_id="P1", resource_id="ICU1")])
    assert not s.is_available("ICU1")
    assert s.is_available("ER1")


def test_state_rejects_double_assignment() -> None:
    with pytest.raises(ValidationError):
        HospitalState(
            patients=[Patient(id="P1", age=50, vitals_history=[_rec()]), Patient(id="P2", age=40, vitals_history=[_rec()])],
            resources=[Resource(id="ICU1", kind=ResourceKind.ICU_BED)],
            assignments=[Assignment(patient_id="P1", resource_id="ICU1"), Assignment(patient_id="P2", resource_id="ICU1")],
        )


def test_state_rejects_assignment_of_non_operational_resource() -> None:
    with pytest.raises(ValidationError):
        HospitalState(
            patients=[Patient(id="P1", age=50, vitals_history=[_rec()])],
            resources=[Resource(id="ICU1", kind=ResourceKind.ICU_BED, operational=False)],
            assignments=[Assignment(patient_id="P1", resource_id="ICU1")],
        )


def test_state_rejects_duplicate_ids() -> None:
    with pytest.raises(ValidationError):
        HospitalState(
            patients=[Patient(id="X1", age=50, vitals_history=[_rec()])],
            resources=[Resource(id="X1", kind=ResourceKind.ER_BED)],
        )


def _probs(critical: float) -> dict[RiskLevel, float]:
    rest = (1 - critical) / 3
    return {RiskLevel.LOW: rest, RiskLevel.MEDIUM: rest, RiskLevel.HIGH: rest, RiskLevel.CRITICAL: critical}


def test_prediction_to_fact() -> None:
    pred = Prediction(patient_id="P1", source="DL", risk=RiskLevel.CRITICAL, probability=0.91,
                      probabilities=_probs(0.91), model_version="gru-test")
    fact = pred.to_fact()
    assert str(fact) == "DL_Risk(P1,Critical,0.91)"
    assert fact.origin == FactOrigin.DL


def test_prediction_rejects_inconsistent_probabilities() -> None:
    with pytest.raises(ValidationError):
        Prediction(patient_id="P1", source="ML", risk=RiskLevel.HIGH, probability=0.87,
                   probabilities=_probs(0.91), model_version="x")


def test_event_discriminated_union_parses_json() -> None:
    adapter = TypeAdapter(Event)
    ev = adapter.validate_python({"type": "resource_status_change", "time": 3, "resource_id": "ICU1", "operational": False})
    assert ev.resource_id == "ICU1" and ev.operational is False


def test_state_json_roundtrip() -> None:
    s = _state()
    assert HospitalState.model_validate_json(s.model_dump_json()) == s
