"""STRIPS action schemas of the simulated emergency department (Block 5).

Facts are ground atoms written as strings, e.g. ``Available(ICU1)``. An action
is applicable in a state iff all its preconditions belong to the state; its
effect removes the delete list then adds the add list.

Search vs planning: Search (Block 4) chose a *configuration*, i.e. which
resource goes to which patient (``Allocated(p,r)`` facts). Planning finds the
*ordered sequence of actions* that reaches a state where this configuration is
in place and the care workflow is done. Every step respects the preconditions:
for instance the ICU transfer needs an ICU reservation and an evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass

from emergency_agent.contracts import PlanStep

# Reservation fact produced for each resource type when it is committed to a patient.
RESERVATION_FACT: dict[str, str] = {
    "Doctor": "DoctorAssigned",
    "Nurse": "NurseAssigned",
    "ICUBed": "ICUReserved",
    "ERBed": "ERBedReserved",
    "ExamRoom": "ExamRoomReserved",
    "Monitor": "MonitorReserved",
}


@dataclass(frozen=True)
class ActionSchema:
    """A parameterised STRIPS operator; placeholders ``{p}`` (patient) and ``{r}`` (resource)."""

    name: str
    params: tuple[str, ...]
    pre: tuple[str, ...]
    add: tuple[str, ...]
    delete: tuple[str, ...]
    description: str = ""

    def ground(self, **binding: str) -> PlanStep:
        """Instantiate the schema with concrete object names."""
        fmt = lambda xs: [x.format(**binding) for x in xs]  # noqa: E731
        return PlanStep(action=self.name, args=[binding[p] for p in self.params],
                        preconditions=fmt(self.pre), add_effects=fmt(self.add), del_effects=fmt(self.delete))


def _reserve(name: str, rtype: str, extra_pre: tuple[str, ...] = (), desc: str = "") -> ActionSchema:
    res = RESERVATION_FACT[rtype]
    return ActionSchema(name, ("p", "r"),
                        pre=("Allocated({p},{r})", "Available({r})", f"{rtype}({{r}})", *extra_pre),
                        add=(f"{res}({{p}},{{r}})", "Holds({p},{r})"),
                        delete=("Available({r})",), description=desc)


_ALL_RESERVATIONS = tuple(f"{f}({{p}},{{r}})" for f in RESERVATION_FACT.values())

SCHEMAS: dict[str, ActionSchema] = {s.name: s for s in [
    _reserve("AssignDoctor", "Doctor", desc="assign the physician chosen by search"),
    _reserve("AssignNurse", "Nurse", desc="affecter l'infirmier choisi"),
    _reserve("ReserveICUBed", "ICUBed", ("CriticalRisk({p})",), desc="assignment: requires CriticalRisk(p) and Available(b)"),
    _reserve("ReserveERBed", "ERBed", desc="reserve an emergency bed"),
    _reserve("ReserveExamRoom", "ExamRoom", desc="reserve the examination room"),
    _reserve("ReserveMonitor", "Monitor", desc="reserve a monitor"),
    ActionSchema("UrgentEvaluation", ("p", "r"), pre=("DoctorAssigned({p},{r})", "RequiresUrgentEvaluation({p})"),
                 add=("Evaluated({p})",), delete=(), description="urgent evaluation by the assigned physician"),
    ActionSchema("StandardEvaluation", ("p", "r"), pre=("DoctorAssigned({p},{r})", "NotUrgent({p})"),
                 add=("Evaluated({p})",), delete=(), description="standard evaluation"),
    ActionSchema("TransferToICU", ("p", "r"), pre=("ICUReserved({p},{r})", "Evaluated({p})", "PatientWaiting({p})"),
                 add=("InICU({p})", "InBed({p})"), delete=("PatientWaiting({p})",),
                 description="transfer to ICU: bed reserved AND patient evaluated"),
    ActionSchema("TransferToERBed", ("p", "r"), pre=("ERBedReserved({p},{r})", "PatientWaiting({p})"),
                 add=("InERBed({p})", "InBed({p})"), delete=("PatientWaiting({p})",),
                 description="settle the patient in an emergency bed"),
    ActionSchema("ExamineInRoom", ("p", "r"), pre=("ExamRoomReserved({p},{r})",), add=("Examined({p})",), delete=(),
                 description="examen en salle"),
    ActionSchema("StartICUMonitoring", ("p",), pre=("InICU({p})",), add=("Monitored({p})",), delete=(),
                 description="monitoring built into the ICU bed"),
    ActionSchema("StartMonitoring", ("p", "r"), pre=("InERBed({p})", "MonitorReserved({p},{r})"),
                 add=("Monitored({p})",), delete=(), description="monitoring in an emergency bed (monitor reserved)"),
    ActionSchema("Reevaluate", ("p", "r"), pre=("Monitored({p})", "Evaluated({p})", "DoctorAssigned({p},{r})"),
                 add=("Reevaluated({p})",), delete=(), description="re-evaluation under monitoring"),
    ActionSchema("ReleaseResource", ("p", "r"), pre=("ToRelease({p},{r})",),
                 add=("Available({r})",), delete=("ToRelease({p},{r})", "Holds({p},{r})", *_ALL_RESERVATIONS),
                 description="release a resource that the new allocation takes away from the patient"),
    ActionSchema("VacateBed", ("p", "r"), pre=("ToVacate({p},{r})",),
                 add=("Available({r})", "PatientWaiting({p})"),
                 delete=("ToVacate({p},{r})", "Holds({p},{r})", "ICUReserved({p},{r})", "ERBedReserved({p},{r})",
                         "InBed({p})", "InICU({p})", "InERBed({p})", "Monitored({p})", "Reevaluated({p})"),
                 description="move the patient out of a reassigned bed"),
]}


def applicable(step: PlanStep, state: frozenset[str]) -> bool:
    """True iff every precondition holds in ``state``."""
    return all(p in state for p in step.preconditions)


def apply(step: PlanStep, state: frozenset[str]) -> frozenset[str]:
    """STRIPS transition: (state − delete) ∪ add."""
    return (state - set(step.del_effects)) | set(step.add_effects)
