"""The integrated intelligent agent (Block 6).

Perceive - deliberate - act loop. None of the components decides alone:

1. **Perception** (Block 1): an event updates the ``HospitalState``; the
   ``ChangeSet`` says which patients and resources are affected.
2. **Learning evidence** (Block 3): ML and DL predict again *only* for affected
   patients. Their outputs replace the old ``ML_Risk`` / ``DL_Risk`` facts.
3. **Reasoning** (Block 2): perception facts are refreshed, the closure is
   recomputed by forward chaining, requirements are extracted, and resolution
   proves the key conclusions (``RequiresICU``) with a trace.
4. **Decision to re-plan**: the agent re-plans if the requirements changed,
   a resource changed, or the remaining plan is no longer valid (an
   unsatisfied precondition detected by the validator). Otherwise it keeps its
   plan and says why.
5. **Search** (Block 4) selects an allocation; **planning** (Block 5) turns it
   into a validated action sequence.
6. **Execution**: one action per tick. Before execution, the action's
   preconditions are checked against the *current* state (execution monitoring).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Literal

from emergency_agent.contracts import (
    Allocation,
    DecisionTrace,
    Event,
    FactOrigin,
    HospitalState,
    PatientStatus,
    Plan,
    PlanStep,
    Prediction,
    Requirement,
    RiskLevel,
    Scenario,
)
from emergency_agent.environment import DEFAULT_OBJECTIVES, ChangeSet, Objectives, advance_time, apply_event, state_to_facts
from emergency_agent.logic import KnowledgeBase, default_rules, extract_requirements, refute
from emergency_agent.logic.kb import record_to_atom
from emergency_agent.planning import build_problem, execute_step, plan, state_facts, validate
from emergency_agent.search import AllocationProblem, solve

from .log import AgentLog

Predictor = Callable[[list], list[Prediction]]


@dataclass
class EmergencyAgent:
    """One agent integrating ML, DL, KB reasoning, search and planning."""

    state: HospitalState
    ml_predict: Predictor
    dl_predict: Predictor
    objectives: Objectives = DEFAULT_OBJECTIVES
    algorithm: Literal["ucs", "astar", "greedy"] = "astar"
    kb: KnowledgeBase = field(default_factory=lambda: KnowledgeBase(rules=default_rules()))
    log: AgentLog = field(default_factory=AgentLog)
    predictions: dict[tuple[str, str], Prediction] = field(default_factory=dict)
    requirements: list[Requirement] = field(default_factory=list)
    allocation: Allocation | None = None
    plan: Plan | None = None
    cursor: int = 0
    traces: list[DecisionTrace] = field(default_factory=list)
    executed: list[str] = field(default_factory=list)

    @classmethod
    def with_trained_models(cls, state: HospitalState, **kwargs) -> "EmergencyAgent":
        """Agent using the saved ML and DL models."""
        from emergency_agent.learning.dl import DLRiskPredictor
        from emergency_agent.learning.ml import MLRiskPredictor

        ml, dl = MLRiskPredictor.load(), DLRiskPredictor.load()
        return cls(state=state, ml_predict=ml.predict, dl_predict=dl.predict, **kwargs)

    # ------------------------------------------------------------------ helpers
    def _active_patients(self) -> list[str]:
        return [p.id for p in self.state.patients if p.status != PatientStatus.DISCHARGED]

    def remaining_steps(self) -> list[PlanStep]:
        """Plan steps not executed yet."""
        return self.plan.steps[self.cursor:] if self.plan else []

    def kb_fact_strings(self) -> set[str]:
        """Current closure as strings (used as planning preconditions)."""
        return {str(a) for a in self.kb.all_facts()}

    # --------------------------------------------------------------- learning
    def _predict(self, patient_ids: set[str]) -> list[Prediction]:
        """ML + DL predictions for the given patients; KB evidence facts are replaced."""
        patients = [p for p in self.state.patients if p.id in patient_ids]
        new = list(self.ml_predict(patients)) + list(self.dl_predict(patients))
        for pid in patient_ids:
            self.kb.retract_where(origin=FactOrigin.ML, subject=pid)
            self.kb.retract_where(origin=FactOrigin.DL, subject=pid)
            for src in ("ML", "DL"):
                self.predictions.pop((pid, src), None)
        for pred in new:
            self.predictions[(pred.patient_id, pred.source)] = pred
            self.kb.tell(record_to_atom(pred.to_fact()), FactOrigin.ML if pred.source == "ML" else FactOrigin.DL)
        return new

    # -------------------------------------------------------------- reasoning
    def _reason(self) -> tuple[list[str], set[str]]:
        """Refresh perception facts, recompute the closure, extract requirements."""
        before = self.kb_fact_strings()
        self.kb.retract_where(origin=FactOrigin.PERCEPTION)
        self.kb.tell_records(state_to_facts(self.state))
        derivations = self.kb.infer()
        self.requirements = extract_requirements(self.kb, self._active_patients())
        new_facts = self.kb_fact_strings() - before
        return [str(d) for d in derivations], new_facts

    def _proofs(self) -> dict[str, list[str]]:
        """Resolution proofs of ``RequiresICU(p)`` for every patient who requires the ICU."""
        base = set(self.kb.base_facts())
        out = {}
        for r in self.requirements:
            query = f"RequiresICU({r.patient_id})"
            if self.kb.holds(query):
                out[query] = refute(query, base, self.kb.rules).trace()
        return out

    # ------------------------------------------------------- search + planning
    def _search_and_plan(self) -> None:
        problem = AllocationProblem(self.state, self.requirements, self.objectives)
        self.allocation = solve(problem, self.algorithm)
        pb = build_problem(self.state, self.allocation, self.requirements, self.kb_fact_strings())
        self.plan = plan(pb)
        self.cursor = 0

    def _deliberate(self, cycle_trigger: Event | None, predictions: list[Prediction], derivations: list[str],
                    new_facts: set[str], reason: str | None) -> DecisionTrace:
        self._search_and_plan()
        trace = DecisionTrace(
            cycle=len(self.traces) + 1, time=self.state.time, trigger=cycle_trigger, predictions=predictions,
            new_facts=[r for r in self.kb.to_records() if str(r) in new_facts],
            inference_trace=derivations, requirements=self.requirements, allocation=self.allocation,
            plan=self.plan, proofs=self._proofs(), replan_reason=reason,
        )
        self.traces.append(trace)
        self.log.cycle(trace, self.kb)
        return trace

    # ------------------------------------------------------------- public API
    def start(self) -> DecisionTrace:
        """Initial deliberation on the initial state."""
        self.log.header(self.state)
        preds = self._predict(set(self._active_patients()))
        derivations, new_facts = self._reason()
        return self._deliberate(None, preds, derivations, new_facts, None)

    def perceive(self, event: Event) -> DecisionTrace | None:
        """Process an environment change; re-plan only if needed. Returns the new trace if re-planned."""
        old_reqs = {(r.patient_id, r.priority, tuple(sorted((n.kind.value, str(n.specialty)) for n in r.needs)))
                    for r in self.requirements}
        self.state, changes = apply_event(self.state, event)
        self.log.event(event, changes)
        preds = self._predict(set(changes.patients_to_repredict)) if changes.patients_to_repredict else []
        if preds:
            self.log.predictions(preds, "réévaluation ML/DL")
        derivations, new_facts = self._reason()
        new_reqs = {(r.patient_id, r.priority, tuple(sorted((n.kind.value, str(n.specialty)) for n in r.needs)))
                    for r in self.requirements}
        reasons = self._replan_reasons(changes, old_reqs != new_reqs)
        if not reasons:
            self.log.keep_plan(new_facts)
            return None
        return self._deliberate(event, preds, derivations, new_facts, " ; ".join(reasons))

    def _replan_reasons(self, changes: ChangeSet, requirements_changed: bool) -> list[str]:
        reasons = []
        if requirements_changed:
            reasons.append("les besoins dérivés par la KB ont changé")
        if changes.changed_resources:
            reasons.append(f"ressource(s) modifiée(s) : {', '.join(sorted(changes.changed_resources))}")
        if self.plan is not None and self.allocation is not None:
            facts = state_facts(self.state, self.allocation, self.kb_fact_strings())
            ok, errors = validate(facts, self.remaining_steps(), frozenset(self.plan.goal))
            if not ok:
                reasons.append("plan restant invalide (" + errors[0] + ")")
        return reasons

    def step(self) -> PlanStep | None:
        """Execute the next action (after checking its preconditions); advance the clock."""
        if not self.remaining_steps():
            self.state = advance_time(self.state)
            return None
        action = self.remaining_steps()[0]
        assert self.allocation is not None
        facts = state_facts(self.state, self.allocation, self.kb_fact_strings())
        missing = [p for p in action.preconditions if p not in facts]
        if missing:  # execution monitoring: never execute an action whose preconditions fail
            self.log.blocked(action, missing)
            self._reason()
            self._deliberate(None, [], [], set(), f"précondition non satisfaite à l'exécution : {', '.join(missing)}")
            return None
        self.state = advance_time(execute_step(self.state, action))
        self.cursor += 1
        self.executed.append(str(action))
        self.log.executed(self.state.time, action, len(self.remaining_steps()))
        return action

    def run(self, events: list[Event], max_ticks: int = 60) -> HospitalState:
        """Start, then interleave scenario events and action execution until everything is done."""
        if not self.traces:
            self.start()
        pending = sorted(events, key=lambda e: e.time)
        for _ in range(max_ticks):
            while pending and pending[0].time <= self.state.time:
                self.perceive(pending.pop(0))
            if not pending and not self.remaining_steps():
                break
            self.step()
        self.log.summary(self)
        return self.state


def run_scenario(scenario: Scenario, algorithm: Literal["ucs", "astar", "greedy"] = "astar") -> EmergencyAgent:
    """Run a scenario end to end with the trained models and return the agent (log, traces, state)."""
    agent = EmergencyAgent.with_trained_models(scenario.initial_state, algorithm=algorithm)
    agent.log.title(scenario.name, scenario.description)
    agent.run(list(scenario.events))
    return agent


__all__ = ["EmergencyAgent", "RiskLevel", "run_scenario"]
