"""The committed scenario files must be valid and match the project statement."""

from __future__ import annotations

import json

import pytest

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import (
    PatientArrival,
    ResourceKind,
    ResourceStatusChange,
    Symptom,
    VitalsUpdate,
    load_scenario,
)

SCENARIO_FILES = ["s1_reference.json", "s2_new_critical_icu_down.json", "s3_p1_deterioration.json"]


@pytest.mark.parametrize("name", SCENARIO_FILES)
def test_scenario_file_is_valid(name: str) -> None:
    load_scenario(SCENARIOS_DIR / name)


def test_committed_files_match_builder(tmp_path) -> None:
    """The JSON files must be exactly what scripts/build_scenarios.py produces."""
    from scripts.build_scenarios import main

    for path in main(tmp_path):
        committed = json.loads((SCENARIOS_DIR / path.name).read_text(encoding="utf-8"))
        assert committed == json.loads(path.read_text(encoding="utf-8")), path.name


def test_reference_scenario_matches_statement() -> None:
    sc = load_scenario(SCENARIOS_DIR / "s1_reference.json")
    st = sc.initial_state
    kinds = [r.kind for r in st.resources]
    assert kinds.count(ResourceKind.DOCTOR) == 2
    assert kinds.count(ResourceKind.ER_BED) == 2
    assert kinds.count(ResourceKind.ICU_BED) == 1
    p1 = st.patient("P1")
    assert p1.age == 72 and p1.vitals.spo2 == 88
    assert {Symptom.CHEST_PAIN, Symptom.SHORTNESS_OF_BREATH} <= set(p1.symptoms)
    assert st.patient("P2").age == 45 and st.patient("P3").age == 30
    assert sc.events == []


def test_dynamic_scenarios_contain_expected_events() -> None:
    s2 = load_scenario(SCENARIOS_DIR / "s2_new_critical_icu_down.json")
    assert any(isinstance(e, PatientArrival) for e in s2.events)
    assert any(isinstance(e, ResourceStatusChange) and e.resource_id == "ICU1" and not e.operational for e in s2.events)
    s3 = load_scenario(SCENARIOS_DIR / "s3_p1_deterioration.json")
    updates = [e for e in s3.events if isinstance(e, VitalsUpdate)]
    assert [u.record.t for u in updates] == [4, 5, 6, 7, 8]
    assert updates[-1].record.heart_rate == 132 and updates[-1].record.spo2 == 87
