"""Block 1 tests: state transitions and state-to-facts conversion."""

from __future__ import annotations

import pytest

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import HospitalState, PatientStatus, load_scenario
from emergency_agent.environment import (
    DEFAULT_OBJECTIVES,
    apply_event,
    assign,
    release,
    set_status,
    state_to_facts,
    waiting_time,
    advance_time,
)


@pytest.fixture
def s1() -> HospitalState:
    return load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state


def _strs(state: HospitalState) -> set[str]:
    return {str(f) for f in state_to_facts(state)}


def test_state_to_facts_matches_statement_vocabulary(s1: HospitalState) -> None:
    facts = _strs(s1)
    expected = {
        "Patient(P1)", "Age(P1,72)", "HeartRate(P1,125)", "OxygenSaturation(P1,88)",
        "Temperature(P1,39)", "HasSymptom(P1,ChestPain)", "HasSymptom(P1,ShortnessOfBreath)",
        "PatientWaiting(P1)", "Doctor(D1)", "Specialty(D1,Cardiology)", "Available(D1)",
        "Bed(ICU1)", "Type(ICU1,ICU)", "Available(ICU1)", "Equipment(MON1)", "Type(MON1,Monitor)",
    }
    assert expected <= facts


def test_perception_never_contains_derived_conclusions(s1: HospitalState) -> None:
    preds = {f.predicate for f in state_to_facts(s1)}
    assert preds.isdisjoint({"LowBloodPressure", "HighRisk", "CriticalRisk", "RequiresICU"})


def test_assignment_changes_availability_facts(s1: HospitalState) -> None:
    s = assign(s1, "P1", "D1")
    facts = _strs(s)
    assert "Assigned(P1,D1)" in facts and "Available(D1)" not in facts
    assert s1 is not s and "Available(D1)" in _strs(s1)  # pure function: original untouched
    assert "Available(D1)" in _strs(release(s, "D1"))


def test_cannot_assign_busy_resource(s1: HospitalState) -> None:
    s = assign(s1, "P1", "ICU1")
    with pytest.raises(ValueError):
        assign(s, "P2", "ICU1")


def test_resource_out_of_service_releases_assignment() -> None:
    sc = load_scenario(SCENARIOS_DIR / "s2_new_critical_icu_down.json")
    state = assign(sc.initial_state, "P1", "ICU1")
    icu_event = sc.events[1]
    new, changes = apply_event(state, icu_event)
    assert not new.resource("ICU1").operational
    assert [a.resource_id for a in changes.released_assignments] == ["ICU1"]
    assert "OutOfService(ICU1)" in _strs(new) and "Available(ICU1)" not in _strs(new)
    assert new.time == icu_event.time


def test_patient_arrival_adds_waiting_patient() -> None:
    sc = load_scenario(SCENARIOS_DIR / "s2_new_critical_icu_down.json")
    new, changes = apply_event(sc.initial_state, sc.events[0])
    assert new.patient("P4").status == PatientStatus.WAITING
    assert changes.patients_to_repredict == {"P4"}


def test_vitals_update_appends_record_and_symptoms() -> None:
    sc = load_scenario(SCENARIOS_DIR / "s3_p1_deterioration.json")
    state = sc.initial_state
    for ev in sc.events:
        state, changes = apply_event(state, ev)
        assert changes.patients_to_repredict == {"P1"}
    p1 = state.patient("P1")
    assert [r.t for r in p1.vitals_history] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert "HeartRate(P1,132)" in _strs(state)
    assert "HasSymptom(P1,ShortnessOfBreath)" in _strs(state)


def test_vitals_update_rejects_stale_record() -> None:
    sc = load_scenario(SCENARIOS_DIR / "s3_p1_deterioration.json")
    state, _ = apply_event(sc.initial_state, sc.events[0])
    with pytest.raises(ValueError):
        apply_event(state, sc.events[0])


def test_status_and_time(s1: HospitalState) -> None:
    s = set_status(advance_time(s1, 3), "P1", PatientStatus.IN_ICU)
    assert "InICU(P1)" in _strs(s) and "PatientWaiting(P1)" not in _strs(s)
    assert waiting_time(s, "P2") == 3


def test_objectives_prioritise_critical() -> None:
    w = DEFAULT_OBJECTIVES.priority_weight
    assert w[max(w, key=lambda r: r.rank)] > sum(v for k, v in w.items() if k.rank < 4)
