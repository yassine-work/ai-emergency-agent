"""Domain entities of the emergency environment (Block 1 contracts).

Design choice: a resource stores whether it is *operational* (in service), not
whether it is *free*. Availability is derived:
``Available(r) <=> operational(r) AND r is not assigned``.
This makes inconsistent states (a resource both free and assigned)
impossible to represent.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import PatientStatus, ResourceKind, Specialty, Symptom

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]*$", max_length=32)]


class _Strict(BaseModel):
    """Base model: unknown fields are rejected so input errors surface early."""

    model_config = ConfigDict(extra="forbid", frozen=False)


class Vitals(_Strict):
    """Physiological measurements at one instant (plausibility ranges, not clinical norms)."""

    heart_rate: Annotated[float, Field(ge=20, le=250, description="beats/min")]
    systolic_bp: Annotated[float, Field(ge=40, le=260, description="mmHg")]
    spo2: Annotated[float, Field(ge=50, le=100, description="oxygen saturation, %")]
    temperature: Annotated[float, Field(ge=30, le=45, description="degrees Celsius")]
    respiratory_rate: Annotated[float, Field(ge=4, le=70, description="breaths/min")]


class VitalsRecord(Vitals):
    """Vitals recorded at measurement index ``t`` (used by the Deep Learning component).

    ``t`` is a per-patient measurement index (one record per monitoring
    interval), independent of the simulation clock ``HospitalState.time``.
    """

    t: Annotated[int, Field(ge=0)]


class Patient(_Strict):
    """A patient of the emergency department.

    ``vitals_history`` is ordered by time; its last record is the current state.
    A form entry with a single measurement is simply a history of length 1.
    """

    id: Identifier
    age: Annotated[int, Field(ge=0, le=120)]
    arrival_time: Annotated[int, Field(ge=0)] = 0
    symptoms: list[Symptom] = Field(default_factory=list)
    vitals_history: Annotated[list[VitalsRecord], Field(min_length=1)]
    status: PatientStatus = PatientStatus.WAITING

    @model_validator(mode="after")
    def _check_history(self) -> "Patient":
        times = [r.t for r in self.vitals_history]
        if times != sorted(times) or len(set(times)) != len(times):
            raise ValueError(f"vitals_history of {self.id} must have strictly increasing t")
        if len(set(self.symptoms)) != len(self.symptoms):
            raise ValueError(f"duplicate symptoms for {self.id}")
        return self

    @property
    def vitals(self) -> VitalsRecord:
        """Most recent vitals."""
        return self.vitals_history[-1]


class Resource(_Strict):
    """A hospital resource (doctor, nurse, bed, room, equipment)."""

    id: Identifier
    kind: ResourceKind
    specialty: Specialty | None = None
    operational: bool = True

    @model_validator(mode="after")
    def _check_specialty(self) -> "Resource":
        if self.kind == ResourceKind.DOCTOR and self.specialty is None:
            raise ValueError(f"doctor {self.id} must have a specialty")
        if self.kind != ResourceKind.DOCTOR and self.specialty is not None:
            raise ValueError(f"only doctors have a specialty ({self.id})")
        return self


class Assignment(_Strict):
    """A resource currently committed to a patient."""

    patient_id: Identifier
    resource_id: Identifier


class HospitalState(_Strict):
    """Complete state of the environment at time ``time``.

    Invariants checked on construction: unique ids, assignments reference
    existing entities, a resource is assigned to at most one patient, and only
    operational resources are assigned.
    """

    time: Annotated[int, Field(ge=0)] = 0
    patients: list[Patient] = Field(default_factory=list)
    resources: list[Resource] = Field(default_factory=list)
    assignments: list[Assignment] = Field(default_factory=list)
    care_facts: list[str] = Field(
        default_factory=list,
        description="completed care steps, e.g. 'Evaluated(P1)', 'Monitored(P1)' (used when re-planning)",
    )

    @model_validator(mode="after")
    def _check_invariants(self) -> "HospitalState":
        patient_ids = [p.id for p in self.patients]
        resource_ids = [r.id for r in self.resources]
        all_ids = patient_ids + resource_ids
        if len(set(all_ids)) != len(all_ids):
            raise ValueError("patient and resource ids must be globally unique")
        by_id = {r.id: r for r in self.resources}
        used: set[str] = set()
        for a in self.assignments:
            if a.patient_id not in patient_ids:
                raise ValueError(f"assignment references unknown patient {a.patient_id}")
            if a.resource_id not in by_id:
                raise ValueError(f"assignment references unknown resource {a.resource_id}")
            if a.resource_id in used:
                raise ValueError(f"resource {a.resource_id} assigned to several patients")
            if not by_id[a.resource_id].operational:
                raise ValueError(f"non-operational resource {a.resource_id} is assigned")
            used.add(a.resource_id)
        return self

    def patient(self, patient_id: str) -> Patient:
        """Return the patient with the given id (KeyError if absent)."""
        for p in self.patients:
            if p.id == patient_id:
                return p
        raise KeyError(patient_id)

    def resource(self, resource_id: str) -> Resource:
        """Return the resource with the given id (KeyError if absent)."""
        for r in self.resources:
            if r.id == resource_id:
                return r
        raise KeyError(resource_id)

    def is_available(self, resource_id: str) -> bool:
        """A resource is available iff it is operational and not assigned."""
        res = self.resource(resource_id)
        return res.operational and all(a.resource_id != resource_id for a in self.assignments)
