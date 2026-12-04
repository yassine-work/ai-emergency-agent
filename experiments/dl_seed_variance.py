"""Variance of the GRU vs LSTM comparison across random seeds (same data split).

Run:  python experiments/dl_seed_variance.py
Output: results/dl/seed_variance.json
"""

from __future__ import annotations

import json

import numpy as np

from emergency_agent.config import GENERATED_DATA_DIR, RESULTS_DIR, SEED
from emergency_agent.learning.data import SEQ_LEN, load_cohort
from emergency_agent.learning.dl.train import (
    Normalizer, TrainConfig, fit_temperature, predict_logits, softmax, train_recurrent,
)
from emergency_agent.learning.evaluation import classification_metrics

SEEDS = [42, 1, 2, 3, 4]


def main() -> None:
    """Train GRU and LSTM with several seeds and report mean ± std of test metrics."""
    cfg = TrainConfig()
    cohort, train_idx, test_idx = load_cohort(GENERATED_DATA_DIR)
    seq, ages, y = cohort.sequences, cohort.ages, cohort.labels
    perm = np.random.default_rng(SEED).permutation(train_idx)
    n_val = int(len(perm) * cfg.val_fraction)
    val_idx, fit_idx = np.sort(perm[:n_val]), np.sort(perm[n_val:])
    flat = seq[fit_idx].reshape(-1, seq.shape[-1])
    norm = Normalizer(flat.mean(0).tolist(), flat.std(0).tolist(), float(ages[fit_idx].mean()), float(ages[fit_idx].std()))
    X = norm.transform(seq, ages)
    out: dict[str, dict[str, list[float]]] = {}
    for cell in ("gru", "lstm"):
        f1s, crit = [], []
        for seed in SEEDS:
            model, _ = train_recurrent(X[fit_idx], y[fit_idx], X[val_idx], y[val_idx], cell, cfg, seed=seed)
            t = fit_temperature(predict_logits(model, X[val_idx], np.full(len(val_idx), SEQ_LEN)), y[val_idx])
            m = classification_metrics(y[test_idx], softmax(predict_logits(model, X[test_idx], np.full(len(test_idx), SEQ_LEN)), t))
            f1s.append(m["macro_f1"])
            crit.append(m["critical_recall"])
        out[cell] = {"macro_f1": f1s, "critical_recall": crit}
        print(f"{cell}: macro-F1 = {np.mean(f1s):.3f} ± {np.std(f1s):.3f} | "
              f"critical recall = {np.mean(crit):.3f} ± {np.std(crit):.3f}  (seeds {SEEDS})")
    (RESULTS_DIR / "dl").mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "dl" / "seed_variance.json").write_text(json.dumps({"seeds": SEEDS, **out}, indent=2) + "\n")


if __name__ == "__main__":
    main()
