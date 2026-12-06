"""Block 4 tests: allocation search (UCS, A*, greedy), heuristic properties, constraints."""

from __future__ import annotations

import itertools

import pytest

from emergency_agent.contracts import (
    Assignment,
    HospitalState,
    Requirement,
    ResourceKind,
    ResourceNeed,
    RiskLevel,
    Specialty,
)
from emergency_agent.search import AllocationProblem, solve
from emergency_agent.search.instances import random_instance

from .test_contracts import _rec


def _reference() -> tuple[HospitalState, list[Requirement]]:
    from emergency_agent.config import SCENARIOS_DIR
    from emergency_agent.contracts import load_scenario

    state = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state
    reqs = [
        Requirement(patient_id="P1", priority=RiskLevel.CRITICAL, needs=[
            ResourceNeed(kind=ResourceKind.ICU_BED), ResourceNeed(kind=ResourceKind.DOCTOR, specialty=Specialty.CARDIOLOGY),
            ResourceNeed(kind=ResourceKind.NURSE)]),
        Requirement(patient_id="P2", priority=RiskLevel.MEDIUM, needs=[
            ResourceNeed(kind=ResourceKind.ER_BED), ResourceNeed(kind=ResourceKind.DOCTOR)]),
        Requirement(patient_id="P3", priority=RiskLevel.LOW, needs=[ResourceNeed(kind=ResourceKind.EXAM_ROOM)]),
    ]
    return state, reqs


def test_reference_allocation_matches_statement() -> None:
    state, reqs = _reference()
    a = solve(AllocationProblem(state, reqs), "astar")
    assert a.assignments["P1"] == ["ICU1", "D1", "N1"]
    assert set(a.assignments["P2"]) == {"D2"} | {a.assignments["P2"][0]} and a.assignments["P2"][0].startswith("ER")
    assert a.assignments["P3"] == ["EX1"]
    assert not a.deferred and not a.degraded


def _all_resources(a) -> list[str]:
    return [r for rs in a.assignments.values() for r in rs]


@pytest.mark.parametrize("seed", range(8))
def test_ucs_and_astar_are_optimal_and_agree(seed: int) -> None:
    state, reqs = random_instance(6, seed)
    ucs = solve(AllocationProblem(state, reqs), "ucs")
    ast = solve(AllocationProblem(state, reqs), "astar")
    greedy = solve(AllocationProblem(state, reqs), "greedy")
    assert ucs.cost == pytest.approx(ast.cost)
    assert ast.stats.expanded <= ucs.stats.expanded
    assert greedy.cost >= ast.cost - 1e-9
    for a in (ucs, ast, greedy):
        used = _all_resources(a)
        assert len(used) == len(set(used)), "a resource is assigned twice"


def _brute_force(problem: AllocationProblem) -> float:
    """Exhaustive optimum (exponential): only for tiny instances."""
    best = float("inf")

    def rec(k: int, used: frozenset[str], g: float) -> None:
        nonlocal best
        if k == problem.n:
            best = min(best, g)
            return
        for o in problem.options(k, used):
            rec(k + 1, used | set(o.resources), g + o.cost)

    rec(0, frozenset(), 0.0)
    return best


@pytest.mark.parametrize("seed", range(5))
def test_astar_matches_brute_force(seed: int) -> None:
    state, reqs = random_instance(4, 100 + seed)
    p = AllocationProblem(state, reqs)
    assert solve(p, "astar").cost == pytest.approx(_brute_force(AllocationProblem(state, reqs)))


@pytest.mark.parametrize("seed", range(5))
def test_heuristic_is_admissible_and_consistent(seed: int) -> None:
    state, reqs = random_instance(5, 200 + seed)
    p = AllocationProblem(state, reqs)
    optimum = _brute_force(AllocationProblem(state, reqs))
    assert p.heuristic(p.initial_state()) <= optimum + 1e-9
    # consistency on every edge of the first two levels
    for opt, s1 in p.successors(p.initial_state()):
        assert p.heuristic(p.initial_state()) <= opt.cost + p.heuristic(s1) + 1e-9
        for opt2, s2 in itertools.islice(p.successors(s1), 30):
            assert p.heuristic(s1) <= opt2.cost + p.heuristic(s2) + 1e-9


def _two_critical(**state_kw) -> tuple[HospitalState, list[Requirement]]:
    from emergency_agent.contracts import Patient, Resource

    patients = [Patient(id=p, age=70, vitals_history=[_rec()]) for p in ("P1", "P4")]
    resources = [Resource(id="ICU1", kind=ResourceKind.ICU_BED), Resource(id="ER1", kind=ResourceKind.ER_BED),
                 Resource(id="MON1", kind=ResourceKind.MONITOR)]
    reqs = [Requirement(patient_id=p, priority=RiskLevel.CRITICAL, needs=[ResourceNeed(kind=ResourceKind.ICU_BED)])
            for p in ("P1", "P4")]
    return HospitalState(patients=patients, resources=resources, **state_kw), reqs


def test_shortage_degrades_gracefully_and_reports() -> None:
    state, reqs = _two_critical()
    a = solve(AllocationProblem(state, reqs), "astar")
    assert sorted(_all_resources(a)) == ["ER1", "ICU1", "MON1"]
    assert len(a.degraded) == 1 and any("degraded mode" in v for v in a.violations)


def test_continuity_of_care_keeps_held_resource() -> None:
    state, reqs = _two_critical(assignments=[Assignment(patient_id="P4", resource_id="ICU1")])
    a = solve(AllocationProblem(state, reqs), "astar")
    assert a.assignments["P4"] == ["ICU1"]  # P1 is first in order but P4 already holds the bed


def test_out_of_service_resources_are_never_allocated() -> None:
    state, reqs = _reference()
    data = state.model_dump()
    for r in data["resources"]:
        if r["id"] == "ICU1":
            r["operational"] = False
    state = HospitalState.model_validate(data)
    a = solve(AllocationProblem(state, reqs), "astar")
    assert "ICU1" not in _all_resources(a) and "P1" in a.degraded
