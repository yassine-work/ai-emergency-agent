"""Shared data contracts between all blocks (single source of truth).

Every module exchanges these pydantic models; JSON Schemas are exported to
``docs/schemas`` by ``scripts/export_schemas.py``.
"""

from .decisions import Allocation, DecisionTrace, Plan, PlanStep, Prediction, SearchStats
from .domain import Assignment, HospitalState, Patient, Resource, Vitals, VitalsRecord
from .enums import (
    FactOrigin,
    PatientStatus,
    ResourceKind,
    RiskLevel,
    Specialty,
    Symptom,
    to_symbol,
)
from .events import Event, PatientArrival, ResourceStatusChange, VitalsUpdate
from .reasoning import FactRecord, Requirement, ResourceNeed
from .scenario import Scenario, load_scenario

__all__ = [
    "Allocation", "Assignment", "DecisionTrace", "Event", "FactOrigin", "FactRecord",
    "HospitalState", "Patient", "PatientArrival", "PatientStatus", "Plan", "PlanStep",
    "Prediction", "Requirement", "Resource", "ResourceKind", "ResourceNeed",
    "ResourceStatusChange", "RiskLevel", "Scenario", "SearchStats", "Specialty", "Symptom",
    "Vitals", "VitalsRecord", "VitalsUpdate", "load_scenario", "to_symbol",
]
