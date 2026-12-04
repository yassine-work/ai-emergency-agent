"""Effect of executing a plan step on the simulated environment (Block 5 -> Block 1).

The STRIPS model and the environment must stay consistent: after executing a
step, ``state_facts(new_state)`` contains the step's add effects (checked by
tests).
"""

from __future__ import annotations

from emergency_agent.contracts import HospitalState, PatientStatus, PlanStep
from emergency_agent.environment.world import add_care_fact, assign, release, set_status

_CARE_FACT = {
    "UrgentEvaluation": "Evaluated",
    "StandardEvaluation": "Evaluated",
    "ExamineInRoom": "Examined",
    "StartICUMonitoring": "Monitored",
    "StartMonitoring": "Monitored",
    "Reevaluate": "Reevaluated",
}
_ASSIGNING = {"AssignDoctor", "AssignNurse", "ReserveICUBed", "ReserveERBed", "ReserveExamRoom", "ReserveMonitor"}


def execute_step(state: HospitalState, step: PlanStep) -> HospitalState:
    """Apply one plan step to the hospital state and return the new state."""
    pid = step.args[0]
    if step.action in _ASSIGNING:
        return assign(state, pid, step.args[1])
    if step.action == "ReleaseResource":
        return release(state, step.args[1])
    if step.action == "VacateBed":
        s = set_status(release(state, step.args[1]), pid, PatientStatus.WAITING)
        care = [f for f in s.care_facts if f not in (f"Monitored({pid})", f"Reevaluated({pid})")]
        return HospitalState.model_validate({**s.model_dump(), "care_facts": care})
    if step.action == "TransferToICU":
        return set_status(state, pid, PatientStatus.IN_ICU)
    if step.action == "TransferToERBed":
        return set_status(state, pid, PatientStatus.UNDER_TREATMENT)
    if step.action in _CARE_FACT:
        return add_care_fact(state, f"{_CARE_FACT[step.action]}({pid})")
    raise ValueError(f"unknown action {step.action}")
