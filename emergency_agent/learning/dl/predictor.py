"""Run-time DL risk predictor: ``Patient.vitals_history`` -> ``Prediction`` (-> ``DL_Risk`` fact)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from emergency_agent.config import MODELS_DIR
from emergency_agent.contracts import Patient, Prediction, RiskLevel
from emergency_agent.learning.data import SEQ_LEN
from emergency_agent.learning.features import patient_to_sequence

from .model import RecurrentRiskClassifier

MODEL_PATH: Path = MODELS_DIR / "dl_risk.pt"
META_PATH: Path = MODELS_DIR / "dl_risk.json"
MIN_HISTORY: int = 2
"""Below two measurements there is no temporal information: the DL component abstains."""


@dataclass
class DLRiskPredictor:
    """Calibrated GRU over the last ``SEQ_LEN`` measurements of a patient."""

    model: RecurrentRiskClassifier
    temperature: float
    mean: np.ndarray
    std: np.ndarray
    age_mean: float
    age_std: float
    version: str

    @classmethod
    def load(cls, model_path: Path = MODEL_PATH, meta_path: Path = META_PATH) -> "DLRiskPredictor":
        """Load the GRU trained by ``emergency_agent.learning.dl.train``."""
        ckpt = torch.load(model_path, map_location="cpu", weights_only=True)
        model = RecurrentRiskClassifier(ckpt["n_features"], ckpt["hidden"], "gru", ckpt["dropout"])
        model.load_state_dict(ckpt["state_dict"])
        model.eval()
        n = ckpt["normalizer"]
        meta = json.loads(meta_path.read_text())
        return cls(model, float(ckpt["temperature"]), np.array(n["mean"]), np.array(n["std"]),
                   float(n["age_mean"]), float(n["age_std"]), meta["model_version"])

    def predict(self, patients: list[Patient]) -> list[Prediction]:
        """Predictions for patients with at least ``MIN_HISTORY`` records (others are skipped)."""
        levels = RiskLevel.ordered()
        out = []
        for p in patients:
            seq, length = patient_to_sequence(p, SEQ_LEN)
            if length < MIN_HISTORY:
                continue
            z = (seq - self.mean) / self.std
            age = np.full((length, 1), (p.age - self.age_mean) / self.age_std)
            x = torch.from_numpy(np.concatenate([z, age], axis=1).astype(np.float32))[None]
            with torch.no_grad():
                logits = self.model(x, torch.tensor([length])).numpy()[0] / self.temperature
            proba = np.exp(logits - logits.max())
            proba /= proba.sum()
            k = int(proba.argmax())
            out.append(Prediction(patient_id=p.id, source="DL", risk=levels[k], probability=float(proba[k]),
                                  probabilities={levels[i]: float(proba[i]) for i in range(4)},
                                  model_version=self.version))
        return out
