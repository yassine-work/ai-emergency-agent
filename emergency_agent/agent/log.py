"""Human-readable journal of the agent (French), showing how the techniques cooperate."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from emergency_agent import DISCLAIMER_FR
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
        self._w(f"SCÉNARIO {name}")
        self._w(description)
        self._w(f"⚠ {DISCLAIMER_FR}")
        self._w("=" * 100)

    def header(self, state: HospitalState) -> None:
        self._w(f"[ÉTAT INITIAL t={state.time}]")
        for p in state.patients:
            v = p.vitals
            self._w(f"  {p.id} : {p.age} ans, FC {v.heart_rate:.0f}, TAS {v.systolic_bp:.0f}, SpO2 {v.spo2:.0f} %, "
                    f"T {v.temperature:.1f} °C, FR {v.respiratory_rate:.0f}, symptômes "
                    f"{[s.value for s in p.symptoms]}, {len(p.vitals_history)} mesure(s)")
        res = ", ".join(f"{r.id}({r.kind.value}{'/' + r.specialty.value if r.specialty else ''})"
                        for r in state.resources)
        self._w(f"  Ressources : {res}")

    def predictions(self, preds: list[Prediction], label: str) -> None:
        for p in sorted(preds, key=lambda x: (x.patient_id, x.source)):
            dist = " ".join(f"{k.value[0]}={v:.2f}" for k, v in p.probabilities.items())
            self._w(f"  [{p.source}] {label} : {p.to_fact()}   (distribution {dist})")

    def cycle(self, trace: DecisionTrace, kb: "KnowledgeBase") -> None:
        self._w("-" * 100)
        head = f"[CYCLE DE DÉLIBÉRATION {trace.cycle} | t={trace.time}]"
        self._w(head + (f"  motif : {trace.replan_reason}" if trace.replan_reason else "  décision initiale"))
        if trace.predictions and trace.cycle == 1:
            self._w("[APPRENTISSAGE] preuves produites par les modèles et insérées dans la KB :")
            self.predictions(trace.predictions, "prédiction")
        base = kb.base_facts()
        by_origin: dict[str, int] = {}
        for o in base.values():
            by_origin[o.value] = by_origin.get(o.value, 0) + 1
        self._w(f"[KB] faits de base : {by_origin} ; faits dérivés : {len(kb.derived())} ; règles : {len(kb.rules)}")
        key = [d for d in trace.inference_trace if d.split("⊢ ")[-1].split("(")[0] in KEY_PREDICATES]
        if key:
            self._w("[DÉDUCTION] chaînage avant (extraits : conclusions clés, règle, prémisses, substitution) :")
            for d in key:
                self._w(f"  {d}")
        for query, proof in trace.proofs.items():
            steps = [l for l in proof if "⇒" in l]
            if self._shown_proofs.get(query) == steps:
                self._w(f"[RÉSOLUTION] {query} : prouvé (même réfutation qu'au cycle précédent, {len(steps)} étapes)")
                continue
            self._shown_proofs[query] = steps
            self._w(f"[RÉSOLUTION] preuve par réfutation de {query} :")
            lines = proof if self.show_full_proofs else [l for l in proof if "⇒" in l or "Conclusion" in l]
            for line in lines:
                self._w(f"  {line}")
        self._w("[BESOINS] exigences transmises à la recherche :")
        for r in trace.requirements:
            needs = ", ".join(n.kind.value + (f":{n.specialty.value}" if n.specialty else "") for n in r.needs) or "aucun"
            self._w(f"  {r.patient_id} priorité {r.priority.value:<8} besoins [{needs}]")
        a = trace.allocation
        if a:
            self._w(f"[RECHERCHE] {a.algorithm.upper()} : coût {a.cost:.2f}, {a.stats.expanded} états développés, "
                    f"{a.stats.generated} générés, {a.stats.time_ms:.1f} ms")
            for pid, rs in a.assignments.items():
                self._w(f"  {pid} ← {', '.join(rs) if rs else '(aucune ressource)'}")
            for v in a.violations:
                self._w(f"  ⚠ {v}")
        pl = trace.plan
        if pl:
            self._w(f"[PLANIFICATION] plan {'VALIDE' if pl.valid else 'INVALIDE'} de {len(pl.steps)} actions "
                    f"({pl.nodes_expanded} nœuds développés) :")
            for i, s in enumerate(pl.steps, 1):
                self._w(f"  {i:>2}. {s}")

    def event(self, event: Event, changes: ChangeSet) -> None:
        self._w("-" * 100)
        if isinstance(event, PatientArrival):
            what = f"arrivée du patient {event.patient.id}"
        elif isinstance(event, ResourceStatusChange):
            what = f"{event.resource_id} {'remis en service' if event.operational else 'HORS SERVICE'}"
        elif isinstance(event, VitalsUpdate):
            r = event.record
            what = (f"nouvelles constantes de {event.patient_id} (mesure {r.t} : FC {r.heart_rate:.0f}, "
                    f"TAS {r.systolic_bp:.0f}, SpO2 {r.spo2:.0f} %)")
        else:  # pragma: no cover
            what = str(event)
        self._w(f"[CHANGEMENT t={event.time}] {what}. {event.description}")
        if changes.released_assignments:
            self._w("  affectations libérées : " + ", ".join(f"{a.resource_id} (de {a.patient_id})"
                                                          for a in changes.released_assignments))

    def keep_plan(self, new_facts: set[str]) -> None:
        key = sorted(f for f in new_facts if f.split("(")[0] in KEY_PREDICATES or "_Risk" in f)
        self._w("[DÉCISION] besoins inchangés et plan restant toujours valide : poursuite du plan actuel"
                + (f" (nouveaux faits : {', '.join(key)})" if key else ""))

    def blocked(self, action: PlanStep, missing: list[str]) -> None:
        self._w(f"[SURVEILLANCE] {action} bloquée : précondition(s) {', '.join(missing)} fausse(s) → replanification")

    def executed(self, time: int, action: PlanStep, remaining: int) -> None:
        self._w(f"[EXÉCUTION t={time}] {action}   (reste {remaining})")

    def summary(self, agent: "EmergencyAgent") -> None:
        self._w("=" * 100)
        s = agent.state
        self._w(f"[BILAN t={s.time}] {len(agent.traces)} cycle(s) de délibération, {len(agent.executed)} actions exécutées")
        for p in s.patients:
            held = [a.resource_id for a in s.assignments if a.patient_id == p.id]
            care = [f.split("(")[0] for f in s.care_facts if f.endswith(f"({p.id})")]
            self._w(f"  {p.id} : statut {p.status.value}, ressources {held}, soins réalisés {care}")
        self._w("=" * 100)
