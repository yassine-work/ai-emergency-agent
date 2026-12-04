"""Block 3 (E3) tests: data generator, feature conversion, feature selection, ML predictor."""

from __future__ import annotations

import numpy as np
import pytest

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import RiskLevel, load_scenario
from emergency_agent.learning.data import SEQ_LEN, VITALS, generate_cohort, split_indices
from emergency_agent.learning.features import patient_to_row, patient_to_sequence
from emergency_agent.learning.ml.predictor import META_PATH, MODEL_PATH
from emergency_agent.learning.ml.train import select_features


@pytest.fixture(scope="module")
def cohort():
    return generate_cohort(n=1500, seed=7)


def test_generator_is_deterministic() -> None:
    a, b = generate_cohort(n=200, seed=3), generate_cohort(n=200, seed=3)
    assert np.array_equal(a.sequences, b.sequences) and a.tabular.equals(b.tabular)
    assert not np.array_equal(a.sequences, generate_cohort(n=200, seed=4).sequences)


def test_generator_shapes_and_imbalance(cohort) -> None:
    assert cohort.sequences.shape == (1500, SEQ_LEN, len(VITALS))
    dist = np.bincount(cohort.labels, minlength=4) / len(cohort.labels)
    assert dist[0] > dist[1] > dist[2] and dist[3] < 0.15  # Low most frequent, Critical rare
    assert cohort.tabular[VITALS].isna().mean().mean() > 0  # missing values present on purpose


def test_deteriorating_patients_are_riskier(cohort) -> None:
    det = cohort.labels[cohort.hidden["trend"] == "deteriorating"].mean()
    stable = cohort.labels[cohort.hidden["trend"] == "stable"].mean()
    assert det > stable


def test_split_is_stratified_and_disjoint(cohort) -> None:
    tr, te = split_indices(cohort.labels)
    assert set(tr).isdisjoint(te) and len(tr) + len(te) == len(cohort.labels)
    assert abs(np.mean(cohort.labels[tr] == 3) - np.mean(cohort.labels[te] == 3)) < 0.02


def test_feature_selection_drops_uninformative_probes(cohort) -> None:
    X = cohort.tabular.drop(columns=["risk"])
    selected, _, _ = select_features(X, cohort.labels, n_permutations=30)
    assert "arrival_hour" not in selected and "weight_kg" not in selected
    assert {"spo2", "heart_rate", "systolic_bp"} <= set(selected)


def test_patient_conversion() -> None:
    p1 = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state.patient("P1")
    row = patient_to_row(p1)
    assert row["spo2"] == 88 and row["sym_chest_pain"] == 1.0 and row["sym_fever"] == 0.0
    seq, length = patient_to_sequence(p1)
    assert length == 4 and seq.shape == (4, len(VITALS)) and seq[-1, VITALS.index("heart_rate")] == 125


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="ML model not trained (python -m emergency_agent.learning.ml.train)")
def test_ml_predictor_outputs_valid_predictions() -> None:
    from emergency_agent.learning.ml import MLRiskPredictor

    state = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state
    preds = {p.patient_id: p for p in MLRiskPredictor.load().predict(state.patients)}
    assert set(preds) == {"P1", "P2", "P3"}
    assert preds["P1"].risk.rank > preds["P3"].risk.rank  # sanity: P1 riskier than P3
    assert preds["P1"].to_fact().predicate == "ML_Risk"
    assert all(abs(sum(p.probabilities.values()) - 1) < 1e-3 for p in preds.values())
    assert META_PATH.exists()
    assert all(isinstance(p.risk, RiskLevel) for p in preds.values())
