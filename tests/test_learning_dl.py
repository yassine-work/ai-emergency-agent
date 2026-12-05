"""Block 3 (E3) tests: recurrent model, calibration helpers, DL predictor."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import Patient, load_scenario
from emergency_agent.environment import apply_event
from emergency_agent.learning.dl.model import RecurrentRiskClassifier
from emergency_agent.learning.dl.predictor import MODEL_PATH
from emergency_agent.learning.dl.train import fit_temperature, softmax, trend_features

needs_model = pytest.mark.skipif(not MODEL_PATH.exists(), reason="DL model not trained (python -m emergency_agent.learning.dl.train)")


@pytest.mark.parametrize("cell", ["gru", "lstm"])
def test_recurrent_model_handles_variable_lengths(cell: str) -> None:
    torch.manual_seed(0)
    model = RecurrentRiskClassifier(6, hidden=8, cell=cell).eval()
    x = torch.randn(3, 8, 6)
    lengths = torch.tensor([8, 4, 2])
    out = model(x, lengths)
    assert out.shape == (3, 4)
    # Padding after the real length must not change the output (packed sequences).
    x2 = x.clone()
    x2[1, 4:] = 99.0
    assert torch.allclose(model(x2, lengths)[1], out[1])


def test_softmax_and_temperature() -> None:
    logits = np.array([[2.0, 1.0, 0.0, -1.0], [0.0, 0.0, 3.0, 0.0]])
    p = softmax(logits)
    assert np.allclose(p.sum(axis=1), 1)
    assert softmax(logits, 4.0)[0].max() < p[0].max()  # higher temperature = softer
    rng = np.random.default_rng(0)
    y = rng.integers(0, 4, 400)
    overconfident = np.eye(4)[y] * 2 + rng.normal(0, 3, (400, 4)) * 2
    assert fit_temperature(overconfident, y) > 1.0  # overconfident logits get softened


def test_trend_features_detect_slope() -> None:
    seq = np.zeros((1, 8, 5))
    seq[0, :, 0] = np.arange(8) * 2.0  # heart rate +2 per step
    f = trend_features(seq, np.array([50]))
    assert f.shape == (1, 16) and np.isclose(f[0, 5], 2.0) and np.isclose(f[0, 10], 14.0)


@needs_model
def test_dl_predictor_on_scenarios() -> None:
    from emergency_agent.learning.dl import DLRiskPredictor

    dl = DLRiskPredictor.load()
    s1 = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state
    preds = {p.patient_id: p for p in dl.predict(s1.patients)}
    assert preds["P1"].risk.rank > preds["P3"].risk.rank
    assert str(preds["P1"].to_fact()).startswith("DL_Risk(P1,")


@needs_model
def test_dl_abstains_without_history() -> None:
    from emergency_agent.learning.dl import DLRiskPredictor

    p1 = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state.patient("P1")
    single = Patient.model_validate({**p1.model_dump(), "vitals_history": [p1.vitals_history[-1].model_dump()]})
    assert DLRiskPredictor.load().predict([single]) == []


@needs_model
def test_dl_risk_increases_when_p1_deteriorates() -> None:
    from emergency_agent.learning.dl import DLRiskPredictor

    dl = DLRiskPredictor.load()
    sc = load_scenario(SCENARIOS_DIR / "s3_p1_deterioration.json")
    state = sc.initial_state
    first = dl.predict([state.patient("P1")])[0]
    for ev in sc.events:
        state, _ = apply_event(state, ev)
    last = dl.predict([state.patient("P1")])[0]
    assert last.risk.rank > first.risk.rank
    assert last.probabilities[last.risk] > 0.7
