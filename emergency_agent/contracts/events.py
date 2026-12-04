"""Events perceived by the agent (environment changes).

Events are a discriminated union on ``type`` so that a JSON event can be
validated and dispatched without ambiguity.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field

from .domain import Identifier, Patient, VitalsRecord
from .enums import Symptom


class _Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time: Annotated[int, Field(ge=0, description="simulation tick at which the event occurs")]
    description: str = ""


class PatientArrival(_Event):
    """A new patient enters the emergency department."""

    type: Literal["patient_arrival"] = "patient_arrival"
    patient: Patient


class ResourceStatusChange(_Event):
    """A resource goes out of service (operational=False) or comes back."""

    type: Literal["resource_status_change"] = "resource_status_change"
    resource_id: Identifier
    operational: bool


class VitalsUpdate(_Event):
    """New measurements (and optionally new symptoms) for an existing patient."""

    type: Literal["vitals_update"] = "vitals_update"
    patient_id: Identifier
    record: VitalsRecord
    new_symptoms: list[Symptom] = Field(default_factory=list)


Event = Annotated[
    Union[PatientArrival, ResourceStatusChange, VitalsUpdate],
    Field(discriminator="type"),
]
