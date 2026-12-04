"""Block 5 tests: STRIPS planning, plan validity, execution consistency, re-planning."""

from __future__ import annotations

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import Allocation, HospitalState, load_scenario
from emergency_agent.environment import apply_event
from emergency_agent.planning import SCHEMAS, build_problem, execute_step, plan, state_facts, validate
from emergency_agent.search import AllocationProblem, solve

from .test_search import _reference

KB = {"CriticalRisk(P1)", "RequiresUrgentEvaluation(P1)"}


def _plan_reference():
    state, reqs = _reference()
    alloc = solve(AllocationProblem(state, reqs), "astar")
    problem = build_problem(state, alloc, reqs, KB)
    return state, reqs, alloc, problem, plan(problem)


def _index(steps, name: str, *args: str) -> int:
    return next(i for i, s in enumerate(steps) if s.action == name and list(args) == s.args[:len(args)])


def test_reference_plan_is_valid_and_ordered() -> None:
    _, _, _, problem, p = _plan_reference()
    assert p.valid and p.steps
    ok, errors = validate(problem.initial, p.steps, problem.goal)
    assert ok, errors
    s = p.steps
    assert _index(s, "ReserveICUBed", "P1") < _index(s, "TransferToICU", "P1")
    assert _index(s, "UrgentEvaluation", "P1") < _index(s, "TransferToICU", "P1")
    assert _index(s, "TransferToICU", "P1") < _index(s, "StartICUMonitoring", "P1") < _index(s, "Reevaluate", "P1")
    assert s[0].args[0] == "P1"  # critical patient first
    assert not any(st.action == "StandardEvaluation" and st.args[0] == "P1" for st in s)  # P1 is urgent


def test_statement_preconditions_of_reserve_icu() -> None:
    step = SCHEMAS["ReserveICUBed"].ground(p="P1", r="ICU1")
    assert {"CriticalRisk(P1)", "Available(ICU1)"} <= set(step.preconditions)
    assert {"ICUReserved(P1,ICU1)"} <= set(step.add_effects) and "Available(ICU1)" in step.del_effects


def test_validator_detects_violated_precondition() -> None:
    _, _, _, problem, p = _plan_reference()
    transfer = _index(p.steps, "TransferToICU", "P1")
    reordered = [p.steps[transfer]] + [st for i, st in enumerate(p.steps) if i != transfer]
    ok, errors = validate(problem.initial, reordered)
    assert not ok and "ICUReserved(P1,ICU1)" in errors[0]


def test_no_icu_reservation_without_critical_risk() -> None:
    state, reqs = _reference()
    alloc = solve(AllocationProblem(state, reqs), "astar")
    p = plan(build_problem(state, alloc, reqs, kb_facts={"RequiresUrgentEvaluation(P1)"}))
    assert not p.valid  # ReserveICUBed is never applicable without CriticalRisk(P1)


def test_execution_matches_strips_model() -> None:
    state, _, alloc, problem, p = _plan_reference()
    for step in p.steps:
        state = execute_step(state, step)
        facts = state_facts(state, alloc, KB)
        assert set(step.add_effects) - {"Available(" + step.args[-1] + ")"} <= facts, step
    assert problem.goal <= state_facts(state, alloc, KB)


def test_icu_failure_invalidates_plan_and_replanning_recovers() -> None:
    state, reqs, alloc, problem, p = _plan_reference()
    done = _index(p.steps, "StartICUMonitoring", "P1") + 1
    for step in p.steps[:done]:
        state = execute_step(state, step)
    event = load_scenario(SCENARIOS_DIR / "s2_new_critical_icu_down.json").events[1]
    state, _ = apply_event(state, event)
    ok, errors = validate(state_facts(state, alloc, KB), p.steps[done:], problem.goal)
    assert not ok and errors
    new_alloc = solve(AllocationProblem(state, reqs), "astar")
    new_plan = plan(build_problem(state, new_alloc, reqs, KB))
    assert new_plan.valid and "ICU1" not in new_alloc.assignments["P1"]
    assert not any(s.action == "UrgentEvaluation" and s.args[0] == "P1" for s in new_plan.steps)  # already evaluated


def test_reallocation_generates_release_actions() -> None:
    state, reqs, alloc, _, p = _plan_reference()
    for step in p.steps:
        state = execute_step(state, step)
    moved = Allocation(algorithm="astar", assignments={**alloc.assignments, "P2": [], "P3": ["EX1"]})
    new_plan = plan(build_problem(state, moved, reqs, KB))
    assert new_plan.valid
    actions = {(s.action, tuple(s.args)) for s in new_plan.steps}
    assert ("ReleaseResource", ("P2", "D2")) in actions and ("VacateBed", ("P2", alloc.assignments["P2"][0])) in actions
    final = state
    for s in new_plan.steps:
        final = execute_step(final, s)
    assert isinstance(final, HospitalState) and all(a.patient_id != "P2" for a in final.assignments)
