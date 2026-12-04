"""Reproducible synthetic cohort generator (shared by the ML and DL components).

**The data are simulated.** No real patient data are used. Each simulated
patient is described by hidden variables, from which observations are derived.

Latent model
------------
* ``condition`` ∈ {cardiac, respiratory, infectious, abdominal, minor}: decides
  *which* vital signs deviate and which symptoms are likely.
* ``s0`` (baseline severity) and ``drift`` (severity change per measurement):
  severity ``s_t = clip(s0 + drift * t + process noise, 0, 1)``. Patients are
  improving, stable or deteriorating.
* Vital signs at step t = physiological baseline + condition-specific
  deviation proportional to ``s_t`` + age effect + per-patient offset +
  measurement noise.

Ground-truth label
------------------
``risk_score = s_T + HORIZON * max(drift, 0) + 0.08 * [age >= 65]``, i.e. the
severity *projected a few steps ahead*. A deteriorating patient is riskier than
a stable patient with the same current vitals (the rationale of early-warning
monitoring). The score is cut into Low / Medium / High / Critical, and 4 % of
labels are flipped to an adjacent class (annotation noise).

Consequence (by design, and measured in the experiments): a model that only sees
the last snapshot (ML) cannot observe the drift; a sequence model (DL) can.

Imperfections added on purpose: measurement noise, 3 % missing values in the
tabular vital signs, two uninformative features (``arrival_hour``,
``weight_kg``), symptom reporting noise, class imbalance.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from emergency_agent.config import SEED
from emergency_agent.contracts import RiskLevel, Symptom

VITALS: list[str] = ["heart_rate", "systolic_bp", "spo2", "temperature", "respiratory_rate"]
SYMPTOMS: list[str] = [s.value for s in Symptom]
CONDITIONS: list[str] = ["cardiac", "respiratory", "infectious", "abdominal", "minor"]
CONDITION_PROBS: list[float] = [0.18, 0.18, 0.24, 0.15, 0.25]
SEQ_LEN: int = 8
HORIZON: float = 3.0
RISK_THRESHOLDS: tuple[float, float, float] = (0.32, 0.55, 0.74)  # Low | Medium | High | Critical
LABEL_NOISE: float = 0.04
MISSING_RATE: float = 0.03

# Deviation weights of each vital sign per condition (fraction of the max deviation).
_W: dict[str, dict[str, float]] = {
    "cardiac":     {"heart_rate": 1.0, "systolic_bp": 1.0, "spo2": 0.5, "temperature": 0.1, "respiratory_rate": 0.5},
    "respiratory": {"heart_rate": 0.7, "systolic_bp": 0.5, "spo2": 1.0, "temperature": 0.4, "respiratory_rate": 1.0},
    "infectious":  {"heart_rate": 0.8, "systolic_bp": 0.7, "spo2": 0.5, "temperature": 1.0, "respiratory_rate": 0.7},
    "abdominal":   {"heart_rate": 0.8, "systolic_bp": 0.8, "spo2": 0.4, "temperature": 0.5, "respiratory_rate": 0.6},
    "minor":       {"heart_rate": 0.6, "systolic_bp": 0.5, "spo2": 0.3, "temperature": 0.3, "respiratory_rate": 0.4},
}
# Baseline value, max deviation at severity 1, measurement noise std, clip range.
_V: dict[str, tuple[float, float, float, tuple[float, float]]] = {
    "heart_rate": (76.0, 62.0, 4.0, (35, 200)),
    "systolic_bp": (126.0, -55.0, 5.0, (55, 210)),
    "spo2": (98.0, -17.0, 0.8, (65, 100)),
    "temperature": (36.9, 2.6, 0.2, (35.0, 41.5)),
    "respiratory_rate": (15.0, 17.0, 1.2, (8, 45)),
}
# Probability of each symptom given the condition (scaled up by severity).
_SYMPTOM_P: dict[str, dict[str, float]] = {
    "cardiac": {"chest_pain": 0.75, "shortness_of_breath": 0.45, "syncope": 0.15, "nausea": 0.2},
    "respiratory": {"shortness_of_breath": 0.8, "cough": 0.6, "chest_pain": 0.2, "confusion": 0.1},
    "infectious": {"fever": 0.8, "cough": 0.35, "headache": 0.3, "confusion": 0.12, "nausea": 0.2},
    "abdominal": {"abdominal_pain": 0.85, "nausea": 0.5, "fever": 0.2},
    "minor": {"headache": 0.25, "trauma": 0.35, "cough": 0.15, "nausea": 0.1},
}
_BACKGROUND_SYMPTOM_P = 0.03  # symptom reported regardless of condition (noise)


@dataclass
class Cohort:
    """A simulated cohort: tabular snapshots, full sequences and hidden variables."""

    tabular: pd.DataFrame  # one row per patient: age, last vitals (with NaN), symptoms, noise features, label
    sequences: np.ndarray  # shape (n, SEQ_LEN, len(VITALS)), complete measurements
    ages: np.ndarray  # shape (n,)
    labels: np.ndarray  # int class index 0..3 (RiskLevel.ordered())
    hidden: pd.DataFrame  # condition, s0, drift, risk_score (never used as model input)


def risk_class(score: np.ndarray) -> np.ndarray:
    """Map risk scores to class indices 0..3."""
    return np.digitize(score, RISK_THRESHOLDS)


def generate_cohort(n: int = 6000, seed: int = SEED) -> Cohort:
    """Generate ``n`` simulated patients deterministically from ``seed``."""
    rng = np.random.default_rng(seed)
    condition = rng.choice(CONDITIONS, size=n, p=CONDITION_PROBS)
    age = np.clip(rng.normal(52, 19, size=n), 18, 97).round().astype(int)
    elderly = (age >= 65).astype(float)

    # Baseline severity: minor conditions are mostly mild; older patients slightly worse.
    s0 = rng.beta(1.6, 4.0, size=n) + 0.05 * elderly
    s0 = np.where(condition == "minor", s0 * 0.5, s0)
    trend = rng.choice(["improving", "stable", "deteriorating"], size=n, p=[0.2, 0.55, 0.25])
    drift = np.select(
        [trend == "improving", trend == "stable", trend == "deteriorating"],
        [rng.uniform(-0.06, -0.01, n), rng.normal(0.0, 0.008, n), rng.uniform(0.03, 0.15, n)],
    )
    drift = np.where(condition == "minor", drift * 0.3, drift)

    steps = np.arange(SEQ_LEN) - (SEQ_LEN - 1)  # last step is t=0 -> s_T = s0 at the final step
    severity = s0[:, None] + drift[:, None] * steps[None, :] + rng.normal(0, 0.015, (n, SEQ_LEN))
    severity = np.clip(severity, 0.0, 1.0)

    seq = np.zeros((n, SEQ_LEN, len(VITALS)))
    for j, v in enumerate(VITALS):
        base, dev, noise, (lo, hi) = _V[v]
        w = np.array([_W[c][v] for c in condition])
        offset = rng.normal(0, abs(dev) * 0.06, n)  # individual physiology
        age_effect = {"heart_rate": -0.05, "systolic_bp": 0.25, "spo2": -0.02}.get(v, 0.0) * (age - 50)
        values = base + offset[:, None] + age_effect[:, None] + dev * w[:, None] * severity
        values = values + rng.normal(0, noise, (n, SEQ_LEN))
        seq[:, :, j] = np.clip(values, lo, hi)
    seq[:, :, VITALS.index("temperature")] = seq[:, :, VITALS.index("temperature")].round(1)
    for v in ("heart_rate", "systolic_bp", "spo2", "respiratory_rate"):
        seq[:, :, VITALS.index(v)] = seq[:, :, VITALS.index(v)].round()

    s_final = severity[:, -1]
    risk_score = s_final + HORIZON * np.maximum(drift, 0) + 0.08 * elderly
    labels = risk_class(risk_score)
    flip = rng.random(n) < LABEL_NOISE
    labels = np.where(flip, np.clip(labels + rng.choice([-1, 1], n), 0, 3), labels)

    # Symptoms reported at the last step, more likely when severe.
    sym = np.zeros((n, len(SYMPTOMS)), dtype=int)
    for k, s in enumerate(SYMPTOMS):
        p_cond = np.array([_SYMPTOM_P[c].get(s, 0.0) for c in condition])
        p = np.clip(p_cond * (0.55 + 0.6 * s_final) + _BACKGROUND_SYMPTOM_P, 0, 0.97)
        sym[:, k] = rng.random(n) < p

    tab = pd.DataFrame({"age": age})
    for j, v in enumerate(VITALS):
        col = seq[:, -1, j].copy()
        col[rng.random(n) < MISSING_RATE] = np.nan
        tab[v] = col
    for k, s in enumerate(SYMPTOMS):
        tab[f"sym_{s}"] = sym[:, k]
    tab["arrival_hour"] = rng.integers(0, 24, n)  # uninformative on purpose
    tab["weight_kg"] = np.clip(rng.normal(75, 14, n), 40, 150).round(1)  # uninformative on purpose
    tab["risk"] = [RiskLevel.ordered()[i].value for i in labels]

    hidden = pd.DataFrame({"condition": condition, "trend": trend, "s0": s0, "drift": drift, "risk_score": risk_score})
    return Cohort(tabular=tab, sequences=seq, ages=age, labels=labels.astype(int), hidden=hidden)


def split_indices(labels: np.ndarray, test_size: float = 0.2, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """Stratified train/test split by patient, shared by ML and DL (same test patients)."""
    from sklearn.model_selection import train_test_split

    idx = np.arange(len(labels))
    train, test = train_test_split(idx, test_size=test_size, stratify=labels, random_state=seed)
    return np.sort(train), np.sort(test)


def save_cohort(cohort: Cohort, out_dir: Path) -> None:
    """Write the cohort and the shared split to ``out_dir``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    train, test = split_indices(cohort.labels)
    cohort.tabular.to_csv(out_dir / "tabular.csv", index_label="patient")
    cohort.hidden.to_csv(out_dir / "hidden.csv", index_label="patient")
    np.savez_compressed(out_dir / "sequences.npz", sequences=cohort.sequences, ages=cohort.ages,
                        labels=cohort.labels, train_idx=train, test_idx=test)


def load_cohort(out_dir: Path) -> tuple[Cohort, np.ndarray, np.ndarray]:
    """Load a saved cohort and its split ``(cohort, train_idx, test_idx)``."""
    z = np.load(out_dir / "sequences.npz")
    tab = pd.read_csv(out_dir / "tabular.csv", index_col="patient")
    hidden = pd.read_csv(out_dir / "hidden.csv", index_col="patient")
    cohort = Cohort(tabular=tab, sequences=z["sequences"], ages=z["ages"], labels=z["labels"], hidden=hidden)
    return cohort, z["train_idx"], z["test_idx"]
