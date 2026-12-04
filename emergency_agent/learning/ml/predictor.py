"""Run-time ML risk predictor: ``Patient`` -> ``Prediction`` (-> ``ML_Risk`` fact)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib

from emergency_agent.contracts import Patient, Prediction, RiskLevel
from emergency_agent.learning.features import patients_to_frame

from emergency_agent.config import MODELS_DIR

MODEL_PATH: Path = MODELS_DIR / "ml_risk.joblib"
META_PATH: Path = MODELS_DIR / "ml_risk.json"


@dataclass
class MLRiskPredictor:
    """Calibrated tabular classifier working on the latest snapshot of a patient."""

    model: Any
    features: list[str]
    version: str

    @classmethod
    def load(cls, model_path: Path = MODEL_PATH, meta_path: Path = META_PATH) -> "MLRiskPredictor":
        """Load the model trained by ``emergency_agent.learning.ml.train``."""
        meta = json.loads(meta_path.read_text())
        return cls(model=joblib.load(model_path), features=meta["features"], version=meta["model_version"])

    def predict(self, patients: list[Patient]) -> list[Prediction]:
        """Risk predictions (most probable class and the full distribution)."""
        if not patients:
            return []
        proba = self.model.predict_proba(patients_to_frame(patients, self.features))
        levels = RiskLevel.ordered()
        out = []
        for p, row in zip(patients, proba):
            row = row / row.sum()
            k = int(row.argmax())
            dist = {levels[i]: float(row[i]) for i in range(4)}
            out.append(Prediction(patient_id=p.id, source="ML", risk=levels[k], probability=float(row[k]),
                                  probabilities=dist, model_version=self.version))
        return out
