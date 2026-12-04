"""State transitions of the environment (Block 1).

All functions are *pure*: they never mutate the given ``HospitalState`` and
return a new validated state. This keeps the agent's history inspectable and
lets Search/Planning simulate transitions safely.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from emergency_agent.contracts import (
    Assignment,
    Event,
    HospitalState,
    PatientArrival,
    PatientStatus,
    ResourceKind,
    ResourceStatusChange,
    VitalsUpdate,
)


@dataclass(frozen=True)
class ChangeSet:
    """What an event changed; used by the agent to re-predict only what is needed."""

    new_patients: frozenset[str] = field(default_factory=frozenset)
    updated_patients: frozenset[str] = field(default_factory=frozenset)
    changed_resources: frozenset[str] = field(default_factory=frozenset)
    released_assignments: tuple[Assignment, ...] = ()

    @property
    def patients_to_repredict(self) -> frozenset[str]:
        """Patients whose ML/DL evidence is stale after this change."""
        return self.new_patients | self.updated_patients

    def is_empty(self) -> bool:
        """True if nothing relevant changed."""
        return not (self.new_patients or self.updated_patients or self.changed_resources)


def _rebuild(state: HospitalState, **updates: object) -> HospitalState:
    """Return a validated copy of ``state`` with the given fields replaced."""
    def dump(value: object) -> object:
        if isinstance(value, list):
            return [dump(v) for v in value]
        return value.model_dump() if hasattr(value, "model_dump") else value

    data = state.model_dump()
    data.update({k: dump(v) for k, v in updates.items()})
    return HospitalState.model_validate(data)  # re-checks every invariant


def apply_event(state: HospitalState, event: Event) -> tuple[HospitalState, ChangeSet]:
    """Apply a perceived event and return ``(new_state, changes)``.

    - ``patient_arrival``: the patient is added as waiting.
    - ``resource_status_change``: if a resource goes out of service while
      assigned, the assignment is released. A patient losing its bed returns
      to the waiting queue and its monitoring facts are dropped; the agent must re-plan.
    - ``vitals_update``: a record is appended to the patient's history and new
      symptoms are added.
    The simulation clock advances to ``event.time`` if it is later.
    """
    time = max(state.time, event.time)
    if isinstance(event, PatientArrival):
        patient = event.patient.model_copy(update={"status": PatientStatus.WAITING})
        new = _rebuild(state, time=time, patients=[*state.patients, patient])
        return new, ChangeSet(new_patients=frozenset({patient.id}))

    if isinstance(event, ResourceStatusChange):
        resources = [r.model_copy(update={"operational": event.operational}) if r.id == event.resource_id else r
                     for r in state.resources]
        released = tuple(a for a in state.assignments if a.resource_id == event.resource_id and not event.operational)
        assignments = [a for a in state.assignments if a not in released]
        patients, care = list(state.patients), list(state.care_facts)
        bed_kinds = {ResourceKind.ICU_BED, ResourceKind.ER_BED}
        for a in released:
            if state.resource(a.resource_id).kind in bed_kinds:
                # The patient loses its bed: back to the waiting queue, monitoring must restart.
                patients = [p.model_copy(update={"status": PatientStatus.WAITING}) if p.id == a.patient_id
                            and p.status in (PatientStatus.IN_ICU, PatientStatus.UNDER_TREATMENT) else p
                            for p in patients]
                care = [f for f in care if f not in (f"Monitored({a.patient_id})", f"Reevaluated({a.patient_id})")]
        new = _rebuild(state, time=time, resources=resources, assignments=assignments, patients=patients,
                       care_facts=care)
        return new, ChangeSet(changed_resources=frozenset({event.resource_id}), released_assignments=released)

    if isinstance(event, VitalsUpdate):
        patients = []
        for p in state.patients:
            if p.id == event.patient_id:
                if event.record.t <= p.vitals_history[-1].t:
                    raise ValueError(f"vitals record t={event.record.t} is not newer than the last one of {p.id}")
                symptoms = [*p.symptoms, *[s for s in event.new_symptoms if s not in p.symptoms]]
                p = p.model_copy(update={"vitals_history": [*p.vitals_history, event.record], "symptoms": symptoms})
            patients.append(p)
        state.patient(event.patient_id)  # KeyError if unknown
        new = _rebuild(state, time=time, patients=patients)
        return new, ChangeSet(updated_patients=frozenset({event.patient_id}))

    raise TypeError(f"unsupported event type: {type(event).__name__}")  # pragma: no cover


def assign(state: HospitalState, patient_id: str, resource_id: str) -> HospitalState:
    """Commit a resource to a patient (validation rejects unavailable resources)."""
    state.patient(patient_id)
    if not state.is_available(resource_id):
        raise ValueError(f"resource {resource_id} is not available")
    return _rebuild(state, assignments=[*state.assignments, Assignment(patient_id=patient_id, resource_id=resource_id)])


def release(state: HospitalState, resource_id: str) -> HospitalState:
    """Free a resource from its current assignment (no-op if it is free)."""
    return _rebuild(state, assignments=[a for a in state.assignments if a.resource_id != resource_id])


def set_status(state: HospitalState, patient_id: str, status: PatientStatus) -> HospitalState:
    """Change the lifecycle status of a patient."""
    state.patient(patient_id)
    patients = [p.model_copy(update={"status": status}) if p.id == patient_id else p for p in state.patients]
    return _rebuild(state, patients=patients)


def advance_time(state: HospitalState, ticks: int = 1) -> HospitalState:
    """Advance the simulation clock."""
    if ticks < 0:
        raise ValueError("ticks must be non-negative")
    return _rebuild(state, time=state.time + ticks)


def waiting_time(state: HospitalState, patient_id: str) -> int:
    """Ticks elapsed since the patient's arrival."""
    return state.time - state.patient(patient_id).arrival_time


def add_care_fact(state: HospitalState, fact: str) -> HospitalState:
    """Record a completed care step (idempotent)."""
    if fact in state.care_facts:
        return state
    return _rebuild(state, care_facts=[*state.care_facts, fact])
