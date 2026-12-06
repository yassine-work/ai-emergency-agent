"""Block 6 integration tests: the full chain ML/DL -> KB -> reasoning -> search -> planning -> re-planning."""

from __future__ import annotations

import pytest

from emergency_agent.agent import EmergencyAgent, run_scenario
from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import (
    PatientStatus,
    Prediction,
    ResourceStatusChange,
    RiskLevel,
    VitalsUpdate,
    load_scenario,
)
from emergency_agent.learning.dl.predictor import MODEL_PATH as DL_PATH
from emergency_agent.learning.ml.predictor import MODEL_PATH as ML_PATH

needs_models = pytest.mark.skipif(not (ML_PATH.exists() and DL_PATH.exists()), reason="trained models missing")


def _stub(source: str, table: dict[str, tuple[RiskLevel, float]]):
    """Deterministic predictor returning fixed predictions (isolates the orchestration logic)."""

    def predict(patients):
        out = []
        for p in patients:
            risk, prob = table.get(p.id, (RiskLevel.LOW, 0.9))
            rest = (1 - prob) / 3
            dist = {r: (prob if r == risk else rest) for r in RiskLevel.ordered()}
            out.append(Prediction(patient_id=p.id, source=source, risk=risk, probability=prob,
                                  probabilities=dist, model_version="stub"))
        return out

    return predict


def _stub_agent(scenario: str, dl_table: dict) -> EmergencyAgent:
    state = load_scenario(SCENARIOS_DIR / scenario).initial_state
    return EmergencyAgent(state=state, ml_predict=_stub("ML", {}), dl_predict=_stub("DL", dl_table))


def test_dl_evidence_drives_icu_allocation_and_plan() -> None:
    agent = _stub_agent("s1_reference.json", {"P1": (RiskLevel.CRITICAL, 0.91)})
    trace = agent.start()
    assert "DL_Risk(P1,Critical,0.91)" in {str(p.to_fact()) for p in trace.predictions}
    assert agent.kb.holds("CriticalRisk(P1)") and agent.kb.holds("RequiresICU(P1)")
    assert "RequiresICU(P1)" in trace.proofs and any("□" in l for l in trace.proofs["RequiresICU(P1)"])
    assert "ICU1" in trace.allocation.assignments["P1"]
    assert trace.plan.valid and any(s.action == "TransferToICU" for s in trace.plan.steps)


def test_without_learning_evidence_no_icu() -> None:
    """Same patient, low-confidence DL evidence: the symbolic rules alone do not conclude Critical."""
    agent = _stub_agent("s1_reference.json", {"P1": (RiskLevel.CRITICAL, 0.55)})
    trace = agent.start()
    assert not agent.kb.holds("RequiresICU(P1)")
    assert "ICU1" not in trace.allocation.assignments["P1"]


def test_update_that_changes_nothing_keeps_plan() -> None:
    """A new but identical measurement of P2 leaves requirements and plan valid: no re-planning."""
    agent = _stub_agent("s1_reference.json", {"P1": (RiskLevel.CRITICAL, 0.91)})
    agent.start()
    agent.step()
    plan_before, cursor_before = agent.plan, agent.cursor
    p2 = agent.state.patient("P2")
    rec = p2.vitals_history[-1].model_copy(update={"t": p2.vitals_history[-1].t + 1})
    assert agent.perceive(VitalsUpdate(time=agent.state.time, patient_id="P2", record=rec)) is None
    assert agent.plan is plan_before and agent.cursor == cursor_before and len(agent.traces) == 1


def test_icu_failure_triggers_replanning_without_icu() -> None:
    agent = _stub_agent("s1_reference.json", {"P1": (RiskLevel.CRITICAL, 0.91)})
    agent.start()
    for _ in range(4):
        agent.step()
    trace = agent.perceive(ResourceStatusChange(time=agent.state.time, resource_id="ICU1", operational=False))
    assert trace is not None and "ICU1" in trace.replan_reason
    assert "ICU1" not in trace.allocation.assignments["P1"] and "P1" in trace.allocation.degraded
    assert trace.plan.valid


def test_execution_monitoring_blocks_invalid_action() -> None:
    agent = _stub_agent("s1_reference.json", {"P1": (RiskLevel.CRITICAL, 0.91)})
    agent.start()
    # Sabotage the environment behind the agent's back: ICU1 out of service without telling it.
    data = agent.state.model_dump()
    for r in data["resources"]:
        if r["id"] == "ICU1":
            r["operational"] = False
    agent.state = type(agent.state).model_validate(data)
    executed = agent.step()
    assert executed is None and len(agent.traces) == 2
    assert "precondition" in agent.traces[-1].replan_reason


@needs_models
def test_scenario_1_end_to_end() -> None:
    agent = run_scenario(load_scenario(SCENARIOS_DIR / "s1_reference.json"))
    assert len(agent.traces) == 1 and agent.traces[0].plan.valid
    p1 = agent.state.patient("P1")
    assert p1.status == PatientStatus.IN_ICU
    held = {a.resource_id for a in agent.state.assignments if a.patient_id == "P1"}
    assert {"ICU1", "D1"} <= held
    assert not agent.remaining_steps()


@needs_models
def test_scenario_2_adapts_to_new_patient_and_icu_failure() -> None:
    agent = run_scenario(load_scenario(SCENARIOS_DIR / "s2_new_critical_icu_down.json"))
    assert len(agent.traces) >= 3
    assert "P4" in agent.traces[1].allocation.assignments
    last = agent.traces[-1]
    assert "ICU1" in last.replan_reason and last.plan.valid
    assert all(a.resource_id != "ICU1" for a in agent.state.assignments)


@needs_models
def test_scenario_3_dl_detects_deterioration_before_ml() -> None:
    agent = run_scenario(load_scenario(SCENARIOS_DIR / "s3_p1_deterioration.json"))
    first_icu = next(t for t in agent.traces if t.allocation and "ICU1" in t.allocation.assignments.get("P1", []))
    preds = {p.source: p for p in first_icu.predictions if p.patient_id == "P1"}
    assert preds["DL"].risk == RiskLevel.CRITICAL and preds["DL"].probability >= 0.7
    assert not (preds["ML"].risk == RiskLevel.CRITICAL and preds["ML"].probability >= 0.7)
    assert agent.traces[0].allocation and "ICU1" not in agent.traces[0].allocation.assignments["P1"]
    assert agent.state.patient("P1").status == PatientStatus.IN_ICU
    assert "continuing the current plan" in agent.log.text()  # some updates did not require re-planning
