"""Scenario files: an initial hospital state plus a timeline of events."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .domain import HospitalState
from .events import Event, PatientArrival, ResourceStatusChange, VitalsUpdate


class Scenario(BaseModel):
    """A reproducible demonstration scenario."""

    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    initial_state: HospitalState
    events: list[Event] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_events(self) -> "Scenario":
        times = [e.time for e in self.events]
        if times != sorted(times):
            raise ValueError("events must be ordered by time")
        patient_ids = {p.id for p in self.initial_state.patients}
        resource_ids = {r.id for r in self.initial_state.resources}
        for e in self.events:
            if isinstance(e, PatientArrival):
                if e.patient.id in patient_ids | resource_ids:
                    raise ValueError(f"arriving patient id {e.patient.id} already exists")
                patient_ids.add(e.patient.id)
            elif isinstance(e, ResourceStatusChange) and e.resource_id not in resource_ids:
                raise ValueError(f"event references unknown resource {e.resource_id}")
            elif isinstance(e, VitalsUpdate) and e.patient_id not in patient_ids:
                raise ValueError(f"event references unknown patient {e.patient_id}")
        return self


def load_scenario(path: str | Path) -> Scenario:
    """Load and validate a scenario JSON file."""
    with Path(path).open(encoding="utf-8") as fh:
        return Scenario.model_validate(json.load(fh))
