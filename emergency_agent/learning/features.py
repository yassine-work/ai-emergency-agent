"""Conversion of contract objects (``Patient``) into model inputs.

The same conversion is used at training time (on simulated data) and at
run time (on patients entered through the interface), which avoids
training/serving skew.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from emergency_agent.contracts import Patient

from .data.generator import SEQ_LEN, SYMPTOMS, VITALS

TABULAR_CANDIDATES: list[str] = ["age", *VITALS, *[f"sym_{s}" for s in SYMPTOMS], "arrival_hour", "weight_kg"]
"""All tabular columns offered to feature selection (the last two are uninformative probes)."""


def patient_to_row(patient: Patient) -> dict[str, float]:
    """Latest snapshot of a patient as a tabular row (features available from the contract)."""
    v = patient.vitals
    row: dict[str, float] = {"age": float(patient.age)}
    row.update({name: float(getattr(v, name)) for name in VITALS})
    present = {s.value for s in patient.symptoms}
    row.update({f"sym_{s}": float(s in present) for s in SYMPTOMS})
    return row


def patients_to_frame(patients: list[Patient], columns: list[str]) -> pd.DataFrame:
    """Rows for several patients restricted to ``columns`` (KeyError if a column is unavailable)."""
    rows = [patient_to_row(p) for p in patients]
    missing = [c for c in columns if c not in rows[0]] if rows else []
    if missing:
        raise KeyError(f"features not available from the Patient contract: {missing}")
    return pd.DataFrame(rows)[columns]


def patient_to_sequence(patient: Patient, seq_len: int = SEQ_LEN) -> tuple[np.ndarray, int]:
    """Last ``seq_len`` vital-sign records as an array of shape (L, len(VITALS)) and its length L."""
    records = patient.vitals_history[-seq_len:]
    arr = np.array([[getattr(r, name) for name in VITALS] for r in records], dtype=np.float32)
    return arr, len(records)
