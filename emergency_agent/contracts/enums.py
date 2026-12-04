"""Controlled vocabularies shared by every module.

Enum values are snake_case strings (JSON-friendly). ``to_symbol`` converts them
into the CamelCase constants used inside the Knowledge Base
(e.g. ``chest_pain`` -> ``ChestPain``).
"""

from __future__ import annotations

from enum import Enum


def to_symbol(value: str) -> str:
    """Convert a snake_case identifier into a CamelCase KB constant."""
    return "".join(part.capitalize() for part in value.split("_"))


class Symptom(str, Enum):
    """Symptoms that can be reported for a patient."""

    CHEST_PAIN = "chest_pain"
    SHORTNESS_OF_BREATH = "shortness_of_breath"
    FEVER = "fever"
    ABDOMINAL_PAIN = "abdominal_pain"
    HEADACHE = "headache"
    CONFUSION = "confusion"
    SYNCOPE = "syncope"
    TRAUMA = "trauma"
    COUGH = "cough"
    NAUSEA = "nausea"


class PatientStatus(str, Enum):
    """Lifecycle of a patient inside the simulated department."""

    WAITING = "waiting"
    UNDER_TREATMENT = "under_treatment"
    IN_ICU = "in_icu"
    DISCHARGED = "discharged"


class ResourceKind(str, Enum):
    """Kinds of hospital resources. Every resource is exclusive (one patient at a time)."""

    DOCTOR = "doctor"
    NURSE = "nurse"
    ER_BED = "er_bed"
    ICU_BED = "icu_bed"
    EXAM_ROOM = "exam_room"
    MONITOR = "monitor"


class Specialty(str, Enum):
    """Doctor specialties."""

    GENERAL = "general"
    CARDIOLOGY = "cardiology"
    PULMONOLOGY = "pulmonology"
    SURGERY = "surgery"


class RiskLevel(str, Enum):
    """Risk categories predicted by ML/DL and used by the reasoning engine."""

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"

    @property
    def rank(self) -> int:
        """Ordinal value: Low=1 ... Critical=4."""
        return _RISK_RANK[self]

    @classmethod
    def ordered(cls) -> list["RiskLevel"]:
        """Risk levels from lowest to highest (also the class-index order of the models)."""
        return [cls.LOW, cls.MEDIUM, cls.HIGH, cls.CRITICAL]


_RISK_RANK: dict[RiskLevel, int] = {
    RiskLevel.LOW: 1,
    RiskLevel.MEDIUM: 2,
    RiskLevel.HIGH: 3,
    RiskLevel.CRITICAL: 4,
}


class FactOrigin(str, Enum):
    """Where a fact of the Knowledge Base comes from (used for traces and retraction)."""

    PERCEPTION = "perception"  # converted from the environment state / interface
    ML = "ml"  # produced by the Machine Learning component
    DL = "dl"  # produced by the Deep Learning component
    DERIVED = "derived"  # inferred by the reasoning engine
