"""Human-readable journal of the agent, showing how the techniques cooperate."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from emergency_agent import DISCLAIMER
from emergency_agent.contracts import (
    DecisionTrace,
    Event,
    HospitalState,
    PatientArrival,
    PlanStep,
    Prediction,
    ResourceStatusChange,
    VitalsUpdate,
)
from emergency_agent.environment import ChangeSet

if TYPE_CHECKING:  # pragma: no cover
    from emergency_agent.logic import KnowledgeBase

    from .orchestrator import EmergencyAgent

KEY_PREDICATES = ("CriticalRisk", "HighRisk", "MediumRisk", "RequiresICU", "RequiresUrgentEvaluation",
                  "RequiresSpecialist", "RequiresERBed", "RequiresExamination", "LowBloodPressure", "Hypoxemia")


@dataclass
class AgentLog:
    """Accumulates log lines; optionally echoes them to stdout."""

    echo: bool = False
    show_full_proofs: bool = True
    lines: list[str] = field(default_factory=list)
    _shown_proofs: dict[str, list[str]] = field(default_factory=dict)

    def _w(self, text: str = "") -> None:
        for line in text.split("\n"):
            self.lines.append(line)
            if self.echo:
                print(line)

    def text(self) -> str:
        """Whole journal."""
        return "\n".join(self.lines)

    # ---------------------------------------------------------------- sections
    def title(self, name: str, description: str) -> None:
        self._w("=" * 100)
        self._w(f"SCENARIO {name}")
        self._w(description)
        self._w(f"⚠ {DISCLAIMER}")
        self._w("=" * 100)

    def header(self, state: HospitalState) -> None:
        self._w(f"[INITIAL STATE t={state.time}]")
        for p in state.patients:
            v = p.vitals
            self._w(f"  {p.id}: {p.age} y/o, HR {v.heart_rate:.0f}, SBP {v.systolic_bp:.0f}, SpO2 {v.spo2:.0f} %, "
                    f"T {v.temperature:.1f} °C, RR {v.respiratory_rate:.0f}, symptoms "
                    f"{[s.value for s in p.symptoms]}, {len(p.vitals_history)} measurement(s)")
        res = ", ".join(f"{r.id}({r.kind.value}{'/' + r.specialty.value if r.specialty else ''})"
                        for r in state.resources)
        self._w(f"  Resources: {res}")

    def predictions(self, preds: list[Prediction], label: str) -> None:
        for p in sorted(preds, key=lambda x: (x.patient_id, x.source)):
            dist = " ".join(f"{k.value[0]}={v:.2f}" for k, v in p.probabilities.items())
            self._w(f"  [{p.source}] {label}: {p.to_fact()}   (distribution {dist})")

    def cycle(self, trace: DecisionTrace, kb: "KnowledgeBase") -> None:
        self._w("-" * 100)
        head = f"[DELIBERATION CYCLE {trace.cycle} | t={trace.time}]"
        self._w(head + (f"  trigger: {trace.replan_reason}" if trace.replan_reason else "  initial decision"))
        if trace.predictions and trace.cycle == 1:
            self._w("[LEARNING] evidence produced by the models and inserted into the KB:")
            self.predictions(trace.predictions, "prediction")
        base = kb.base_facts()
        by_origin: dict[str, int] = {}
        for o in base.values():
            by_origin[o.value] = by_origin.get(o.value, 0) + 1
        self._w(f"[KB] base facts: {by_origin}; derived facts: {len(kb.derived())}; rules: {len(kb.rules)}")
        key = [d for d in trace.inference_trace if d.split("⊢ ")[-1].split("(")[0] in KEY_PREDICATES]
        if key:
            self._w("[DEDUCTION] forward chaining (excerpts: key conclusions, rule, premises, substitution):")
            for d in key:
                self._w(f"  {d}")
        for query, proof in trace.proofs.items():
            steps = [l for l in proof if "⇒" in l]
            if self._shown_proofs.get(query) == steps:
                self._w(f"[RESOLUTION] {query}: proven (same refutation as in the previous cycle, {len(steps)} steps)")
                continue
            self._shown_proofs[query] = steps
            self._w(f"[RESOLUTION] refutation proof of {query}:")
            lines = proof if self.show_full_proofs else [l for l in proof if "⇒" in l or "Conclusion" in l]
            for line in lines:
                self._w(f"  {line}")
        self._w("[REQUIREMENTS] passed on to search:")
        for r in trace.requirements:
            needs = ", ".join(n.kind.value + (f":{n.specialty.value}" if n.specialty else "") for n in r.needs) or "none"
            self._w(f"  {r.patient_id} priority {r.priority.value:<8} needs [{needs}]")
        a = trace.allocation
        if a:
            self._w(f"[SEARCH] {a.algorithm.upper()}: cost {a.cost:.2f}, {a.stats.expanded} states expanded, "
                    f"{a.stats.generated} generated, {a.stats.time_ms:.1f} ms")
            for pid, rs in a.assignments.items():
                self._w(f"  {pid} ← {', '.join(rs) if rs else '(no resource)'}")
            for v in a.violations:
                self._w(f"  ⚠ {v}")
        pl = trace.plan
        if pl:
            self._w(f"[PLANNING] {'VALID' if pl.valid else 'INVALID'} plan of {len(pl.steps)} actions "
                    f"({pl.nodes_expanded} nodes expanded):")
            for i, s in enumerate(pl.steps, 1):
                self._w(f"  {i:>2}. {s}")

    def event(self, event: Event, changes: ChangeSet) -> None:
        self._w("-" * 100)
        if isinstance(event, PatientArrival):
            what = f"arrival of patient {event.patient.id}"
        elif isinstance(event, ResourceStatusChange):
            what = f"{event.resource_id} {'back in service' if event.operational else 'OUT OF SERVICE'}"
        elif isinstance(event, VitalsUpdate):
            r = event.record
            what = (f"new vital signs for {event.patient_id} (measurement {r.t}: HR {r.heart_rate:.0f}, "
                    f"SBP {r.systolic_bp:.0f}, SpO2 {r.spo2:.0f} %)")
        else:  # pragma: no cover
            what = str(event)
        self._w(f"[CHANGE t={event.time}] {what}. {event.description}")
        if changes.released_assignments:
            self._w("  released assignments: " + ", ".join(f"{a.resource_id} (from {a.patient_id})"
                                                          for a in changes.released_assignments))

    def keep_plan(self, new_facts: set[str]) -> None:
        key = sorted(f for f in new_facts if f.split("(")[0] in KEY_PREDICATES or "_Risk" in f)
        self._w("[DECISION] requirements unchanged and remaining plan still valid: continuing the current plan"
                + (f" (new facts: {', '.join(key)})" if key else ""))

    def blocked(self, action: PlanStep, missing: list[str]) -> None:
        self._w(f"[MONITORING] {action} blocked: false precondition(s) {', '.join(missing)} → replanning")

    def executed(self, time: int, action: PlanStep, remaining: int) -> None:
        self._w(f"[EXECUTION t={time}] {action}   ({remaining} left)")

    def summary(self, agent: "EmergencyAgent") -> None:
        self._w("=" * 100)
        s = agent.state
        self._w(f"[SUMMARY t={s.time}] {len(agent.traces)} deliberation cycle(s), {len(agent.executed)} actions executed")
        for p in s.patients:
            held = [a.resource_id for a in s.assignments if a.patient_id == p.id]
            care = [f.split("(")[0] for f in s.care_facts if f.endswith(f"({p.id})")]
            self._w(f"  {p.id}: status {p.status.value}, resources {held}, care delivered {care}")
        self._w("=" * 100)
