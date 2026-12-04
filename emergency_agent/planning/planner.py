"""Planning problem construction, A* planner and plan validator (Block 5).

* ``build_problem`` turns the current hospital state, the allocation chosen by
  Search and the KB conclusions into an initial STRIPS state, a goal and the
  set of ground actions.
* ``plan`` runs A* in the space of STRIPS states. Its heuristic
  ``h = ceil(#unsatisfied goals / M)``, where ``M`` is the largest number of
  goal atoms one action can add, is admissible: each action achieves at most
  ``M`` goals. The plan found therefore has minimum length. Ties are broken in
  favour of actions of higher-priority patients, so critical care comes first.
* ``validate`` replays a plan on a state and reports the first unsatisfied
  precondition. It is independent of the planner and is used by the agent to
  detect that a plan has become obsolete.
"""

from __future__ import annotations

import heapq
import itertools
import math
from dataclasses import dataclass, field

from emergency_agent.contracts import (
    Allocation,
    HospitalState,
    PatientStatus,
    Plan,
    PlanStep,
    Requirement,
    ResourceKind,
)

from .strips import RESERVATION_FACT, SCHEMAS, applicable, apply

TYPE_PREDICATE: dict[ResourceKind, str] = {
    ResourceKind.DOCTOR: "Doctor",
    ResourceKind.NURSE: "Nurse",
    ResourceKind.ICU_BED: "ICUBed",
    ResourceKind.ER_BED: "ERBed",
    ResourceKind.EXAM_ROOM: "ExamRoom",
    ResourceKind.MONITOR: "Monitor",
}


@dataclass
class PlanningProblem:
    """Initial state, goal and ground actions."""

    initial: frozenset[str]
    goal: frozenset[str]
    actions: list[PlanStep]
    priority_index: dict[str, int] = field(default_factory=dict)


def state_facts(state: HospitalState, allocation: Allocation, kb_facts: set[str]) -> frozenset[str]:
    """STRIPS facts describing the current situation and the target allocation.

    ``kb_facts`` are conclusions of the reasoning engine used as preconditions
    (``CriticalRisk(p)``, ``RequiresUrgentEvaluation(p)``).
    """
    facts: set[str] = set()
    kind = {r.id: r.kind for r in state.resources}
    holder = {a.resource_id: a.patient_id for a in state.assignments}
    for r in state.resources:
        facts.add(f"{TYPE_PREDICATE[r.kind]}({r.id})")
        if r.operational and r.id not in holder:
            facts.add(f"Available({r.id})")
    allocated = {(p, r) for p, rs in allocation.assignments.items() for r in rs}
    for p in state.patients:
        if p.status == PatientStatus.DISCHARGED:
            continue
        if p.status == PatientStatus.WAITING:
            facts.add(f"PatientWaiting({p.id})")
        facts.add(f"RequiresUrgentEvaluation({p.id})" if f"RequiresUrgentEvaluation({p.id})" in kb_facts
                  else f"NotUrgent({p.id})")
        if f"CriticalRisk({p.id})" in kb_facts:
            facts.add(f"CriticalRisk({p.id})")
    for a in state.assignments:
        pid, rid = a.patient_id, a.resource_id
        t = TYPE_PREDICATE[kind[rid]]
        facts |= {f"Holds({pid},{rid})", f"{RESERVATION_FACT[t]}({pid},{rid})"}
        status = state.patient(pid).status
        in_this_bed = (t == "ICUBed" and status == PatientStatus.IN_ICU) or \
                      (t == "ERBed" and status == PatientStatus.UNDER_TREATMENT)
        if in_this_bed:
            facts |= {"InBed(" + pid + ")", ("InICU(" if t == "ICUBed" else "InERBed(") + pid + ")"}
        if (pid, rid) not in allocated:
            facts.add(f"ToVacate({pid},{rid})" if in_this_bed else f"ToRelease({pid},{rid})")
    facts |= set(state.care_facts)
    facts |= {f"Allocated({p},{r})" for p, r in allocated}
    return frozenset(facts)


def goal_facts(state: HospitalState, allocation: Allocation) -> frozenset[str]:
    """Goal: allocation in place and care workflow completed for each served patient."""
    kind = {r.id: r.kind for r in state.resources}
    goal: set[str] = set()
    for pid, rids in allocation.assignments.items():
        types = {TYPE_PREDICATE[kind[r]]: r for r in rids}
        goal |= {f"{RESERVATION_FACT[t]}({pid},{r})" for t, r in types.items()}
        has_doctor = "Doctor" in types
        if has_doctor:
            goal.add(f"Evaluated({pid})")
        monitored = False
        if "ICUBed" in types and has_doctor:
            goal.add(f"InICU({pid})")
            monitored = True
        if "ERBed" in types:
            goal.add(f"InERBed({pid})")
            monitored = "Monitor" in types
        if monitored:
            goal.add(f"Monitored({pid})")
            if has_doctor:
                goal.add(f"Reevaluated({pid})")
        if "ExamRoom" in types:
            goal.add(f"Examined({pid})")
    return frozenset(goal)


def ground_actions(state: HospitalState, allocation: Allocation, initial: frozenset[str]) -> list[PlanStep]:
    """Ground only the actions that can matter: allocated pairs, release/vacate pairs, patients."""
    kind = {r.id: r.kind for r in state.resources}
    by_type = {
        "Doctor": ["AssignDoctor", "UrgentEvaluation", "StandardEvaluation", "Reevaluate"],
        "Nurse": ["AssignNurse"],
        "ICUBed": ["ReserveICUBed", "TransferToICU"],
        "ERBed": ["ReserveERBed", "TransferToERBed"],
        "ExamRoom": ["ReserveExamRoom", "ExamineInRoom"],
        "Monitor": ["ReserveMonitor", "StartMonitoring"],
    }
    steps: list[PlanStep] = []
    for pid, rids in allocation.assignments.items():
        for r in rids:
            for name in by_type[TYPE_PREDICATE[kind[r]]]:
                steps.append(SCHEMAS[name].ground(p=pid, r=r))
        steps.append(SCHEMAS["StartICUMonitoring"].ground(p=pid))
    for fact in sorted(initial):
        for name, prefix in (("ReleaseResource", "ToRelease("), ("VacateBed", "ToVacate(")):
            if fact.startswith(prefix):
                pid, rid = fact[len(prefix):-1].split(",")
                steps.append(SCHEMAS[name].ground(p=pid, r=rid))
    return steps


def build_problem(state: HospitalState, allocation: Allocation, requirements: list[Requirement],
                  kb_facts: set[str]) -> PlanningProblem:
    """Assemble the planning problem from the outputs of Blocks 1, 2 and 4."""
    initial = state_facts(state, allocation, kb_facts)
    goal = set(goal_facts(state, allocation))
    for fact in initial:  # resources taken away by the new allocation must actually be freed
        if fact.startswith(("ToRelease(", "ToVacate(")):
            goal.add(f"Available({fact[fact.index(',') + 1:-1]})")
    goal = frozenset(goal)
    order = sorted(requirements, key=lambda r: -r.priority.rank)
    return PlanningProblem(initial, goal, ground_actions(state, allocation, initial),
                           {r.patient_id: i for i, r in enumerate(order)})


def plan(problem: PlanningProblem, max_expansions: int = 200_000) -> Plan:
    """A* forward planning; returns a validated plan (``valid=False`` if the goal is unreachable)."""
    goal = problem.goal
    m = max([len(goal & set(a.add_effects)) for a in problem.actions] + [1])

    def h(s: frozenset[str]) -> int:
        return math.ceil(len(goal - s) / m)

    def release_first(a: PlanStep) -> int:
        return 0 if a.action in ("ReleaseResource", "VacateBed") else 1

    tie = itertools.count()
    start = problem.initial
    frontier = [(h(start), 0, (0, 0), next(tie), 0, start)]
    parent: dict[frozenset[str], tuple[frozenset[str], PlanStep]] = {}
    best_g = {start: 0}
    expanded = 0
    while frontier and expanded < max_expansions:
        _, _, _, _, g, s = heapq.heappop(frontier)
        if g > best_g[s]:
            continue
        if goal <= s:
            steps = _extract(parent, s)
            ok, _ = validate(problem.initial, steps, goal)
            return Plan(steps=steps, goal=sorted(goal), valid=ok, nodes_expanded=expanded)
        expanded += 1
        for a in problem.actions:
            if not applicable(a, s):
                continue
            s2 = apply(a, s)
            if s2 == s:
                continue
            g2 = g + 1
            if g2 < best_g.get(s2, math.inf):
                best_g[s2] = g2
                parent[s2] = (s, a)
                prio = (release_first(a), problem.priority_index.get(a.args[0], 99))
                heapq.heappush(frontier, (g2 + h(s2), -g2, prio, next(tie), g2, s2))
    return Plan(steps=[], goal=sorted(goal), valid=False, nodes_expanded=expanded)


def _extract(parent: dict[frozenset[str], tuple[frozenset[str], PlanStep]], s: frozenset[str]) -> list[PlanStep]:
    steps = []
    while s in parent:
        s, a = parent[s]
        steps.append(a)
    return steps[::-1]


def validate(initial: frozenset[str], steps: list[PlanStep], goal: frozenset[str] | None = None) -> tuple[bool, list[str]]:
    """Replay ``steps`` from ``initial``; report unsatisfied preconditions and unreached goals."""
    s = initial
    for i, step in enumerate(steps, start=1):
        missing = [p for p in step.preconditions if p not in s]
        if missing:
            return False, [f"étape {i} {step} : précondition(s) non satisfaite(s) : {', '.join(missing)}"]
        s = apply(step, s)
    if goal is not None and not goal <= s:
        return False, [f"but non atteint : {', '.join(sorted(goal - s))}"]
    return True, []
