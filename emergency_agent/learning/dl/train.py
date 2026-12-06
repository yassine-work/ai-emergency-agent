"""Deep Learning pipeline: GRU on vital-sign sequences, baselines, calibration, evaluation.

Methodology
-----------
* Same patients and same train/test split as the ML component (fair comparison).
* Inputs: the 5 vital signs at each step plus age (static, repeated), standardised
  with training-set statistics.
* Variable length: during training each sequence is randomly cut to its last
  L ∈ [3, 8] measurements (data augmentation), because real patients have short
  histories (P1 has 4 records in scenario 1).
* Imbalance: class-weighted cross-entropy (inverse class frequency).
* Model selection: early stopping on validation macro-F1 (15 % of the training set).
* Calibration: temperature scaling fitted on the validation set.
* Baselines evaluated on the same test set:
  - ``snapshot_logreg``: logistic regression on the last measurement + age
    (what a non-sequential model sees);
  - ``trend_features_logreg``: logistic regression on hand-crafted trend
    features (last value, slope, delta over the window), a strong non-deep
    baseline;
  - ``lstm``: same architecture with an LSTM cell (ablation).
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from torch import nn

from emergency_agent.config import GENERATED_DATA_DIR, MODELS_DIR, RESULTS_DIR, SEED, set_global_seed
from emergency_agent.learning.data import SEQ_LEN, load_cohort
from emergency_agent.learning.evaluation import classification_metrics, plot_confusion, plot_reliability

from .model import RecurrentRiskClassifier
from .predictor import META_PATH, MODEL_PATH

OUT_DIR = RESULTS_DIR / "dl"
MIN_TRAIN_LEN = 3


@dataclass
class TrainConfig:
    """Hyper-parameters of the recurrent model."""

    hidden: int = 32
    dropout: float = 0.2
    lr: float = 3e-3
    batch_size: int = 128
    max_epochs: int = 80
    patience: int = 12
    val_fraction: float = 0.15


@dataclass
class Normalizer:
    """Standardisation statistics (fitted on training data only)."""

    mean: list[float]
    std: list[float]
    age_mean: float
    age_std: float

    def transform(self, seq: np.ndarray, age: np.ndarray | float) -> np.ndarray:
        """``seq`` (..., T, 5) and ``age`` -> standardised (..., T, 6) array."""
        z = (seq - np.array(self.mean)) / np.array(self.std)
        a = (np.asarray(age, dtype=float) - self.age_mean) / self.age_std
        a = np.broadcast_to(np.asarray(a)[..., None, None], z.shape[:-1] + (1,))
        return np.concatenate([z, a], axis=-1).astype(np.float32)


def _batch(x: np.ndarray, lengths: np.ndarray) -> tuple[torch.Tensor, torch.Tensor]:
    """Right-align each kept window at the start of the tensor (padding at the end)."""
    n, t, f = x.shape
    out = np.zeros((n, t, f), dtype=np.float32)
    for i, L in enumerate(lengths):
        out[i, :L] = x[i, t - L:]
    return torch.from_numpy(out), torch.from_numpy(lengths.astype(np.int64))


def predict_logits(model: nn.Module, x: np.ndarray, lengths: np.ndarray, batch: int = 512) -> np.ndarray:
    """Logits for standardised sequences ``x`` truncated to ``lengths``."""
    model.eval()
    outs = []
    with torch.no_grad():
        for i in range(0, len(x), batch):
            xb, lb = _batch(x[i:i + batch], lengths[i:i + batch])
            outs.append(model(xb, lb).numpy())
    return np.concatenate(outs)


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    """Numerically stable softmax with temperature."""
    z = logits / temperature
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_temperature(logits: np.ndarray, y: np.ndarray) -> float:
    """Temperature minimising validation negative log-likelihood (grid search, 1-D)."""
    grid = np.linspace(0.5, 4.0, 71)
    nll = [-np.mean(np.log(softmax(logits, t)[np.arange(len(y)), y] + 1e-12)) for t in grid]
    return float(grid[int(np.argmin(nll))])


def train_recurrent(x_tr: np.ndarray, y_tr: np.ndarray, x_val: np.ndarray, y_val: np.ndarray,
                    cell: str, cfg: TrainConfig, seed: int = SEED) -> tuple[nn.Module, dict[str, Any]]:
    """Train a recurrent classifier with length augmentation and early stopping."""
    from sklearn.metrics import f1_score

    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = RecurrentRiskClassifier(x_tr.shape[-1], cfg.hidden, cell, cfg.dropout)
    counts = np.bincount(y_tr, minlength=4)
    weights = torch.tensor(len(y_tr) / (4 * np.maximum(counts, 1)), dtype=torch.float32)
    loss_fn = nn.CrossEntropyLoss(weight=weights)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.lr)
    val_len = np.full(len(y_val), SEQ_LEN)
    best_f1, best_state, best_epoch, bad = -1.0, None, 0, 0
    history = []
    for epoch in range(cfg.max_epochs):
        model.train()
        order = rng.permutation(len(y_tr))
        lengths = rng.integers(MIN_TRAIN_LEN, SEQ_LEN + 1, len(y_tr))
        total = 0.0
        for i in range(0, len(order), cfg.batch_size):
            idx = order[i:i + cfg.batch_size]
            xb, lb = _batch(x_tr[idx], lengths[idx])
            opt.zero_grad()
            loss = loss_fn(model(xb, lb), torch.from_numpy(y_tr[idx]))
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        val_f1 = float(f1_score(y_val, predict_logits(model, x_val, val_len).argmax(1), average="macro"))
        history.append({"epoch": epoch + 1, "train_loss": total / len(y_tr), "val_macro_f1": val_f1})
        if val_f1 > best_f1:
            best_f1, best_epoch, bad = val_f1, epoch + 1, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= cfg.patience:
                break
    assert best_state is not None
    model.load_state_dict(best_state)
    return model, {"best_epoch": best_epoch, "best_val_macro_f1": best_f1, "epochs_run": len(history),
                   "history": history}


def trend_features(seq: np.ndarray, age: np.ndarray) -> np.ndarray:
    """Hand-crafted features: last value, least-squares slope and total change of each vital + age."""
    t = np.arange(seq.shape[1]) - (seq.shape[1] - 1) / 2
    slope = np.einsum("t,ntf->nf", t, seq - seq.mean(axis=1, keepdims=True)) / np.sum(t ** 2)
    return np.c_[seq[:, -1, :], slope, seq[:, -1, :] - seq[:, 0, :], age]


def run(out_dir: Path = OUT_DIR, cfg: TrainConfig | None = None) -> dict[str, Any]:
    """Execute the full DL experiment, save the deployed GRU and return the report."""
    cfg = cfg or TrainConfig()
    set_global_seed(SEED)
    torch.set_num_threads(4)
    cohort, train_idx, test_idx = load_cohort(GENERATED_DATA_DIR)
    seq, ages, y = cohort.sequences, cohort.ages, cohort.labels
    trend = cohort.hidden["trend"].to_numpy()

    rng = np.random.default_rng(SEED)
    perm = rng.permutation(train_idx)
    n_val = int(len(perm) * cfg.val_fraction)
    val_idx, fit_idx = np.sort(perm[:n_val]), np.sort(perm[n_val:])

    flat = seq[fit_idx].reshape(-1, seq.shape[-1])
    norm = Normalizer(mean=flat.mean(0).tolist(), std=flat.std(0).tolist(),
                      age_mean=float(ages[fit_idx].mean()), age_std=float(ages[fit_idx].std()))
    X = norm.transform(seq, ages)

    report: dict[str, Any] = {"config": asdict(cfg), "n_fit": int(len(fit_idx)), "n_val": int(len(val_idx)),
                              "n_test": int(len(test_idx)), "seed": SEED, "models": {}}
    full = np.full(len(test_idx), SEQ_LEN)
    short = np.full(len(test_idx), 4)  # same history length as P1 in scenario 1
    deployed: dict[str, Any] = {}
    for cell in ("gru", "lstm"):
        t0 = time.perf_counter()
        model, info = train_recurrent(X[fit_idx], y[fit_idx], X[val_idx], y[val_idx], cell, cfg)
        temperature = fit_temperature(predict_logits(model, X[val_idx], np.full(len(val_idx), SEQ_LEN)), y[val_idx])
        logits_full = predict_logits(model, X[test_idx], full)
        proba_full = softmax(logits_full, temperature)
        uncal = classification_metrics(y[test_idx], softmax(logits_full, 1.0))
        metrics = classification_metrics(y[test_idx], proba_full)
        metrics_short = classification_metrics(y[test_idx], softmax(predict_logits(model, X[test_idx], short), temperature))
        by_trend = {t: classification_metrics(y[test_idx][trend[test_idx] == t], proba_full[trend[test_idx] == t])["macro_f1"]
                    for t in ("improving", "stable", "deteriorating")}
        report["models"][cell] = {
            "training": {k: v for k, v in info.items() if k != "history"},
            "temperature": temperature,
            "test_full_length": metrics,
            "test_full_length_uncalibrated": {k: uncal[k] for k in ("macro_f1", "log_loss", "ece", "brier")},
            "test_length_4": {k: metrics_short[k] for k in ("accuracy", "macro_f1", "critical_recall")},
            "test_macro_f1_by_trend": by_trend,
            "n_parameters": int(sum(p.numel() for p in model.parameters())),
            "fit_seconds": round(time.perf_counter() - t0, 1),
        }
        (out_dir / f"{cell}_history.json").parent.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{cell}_history.json").write_text(json.dumps(info["history"], indent=1))
        deployed[cell] = (model, temperature, proba_full)
        print(f"  {cell}: test macro-F1 = {metrics['macro_f1']:.3f} (len 4: {metrics_short['macro_f1']:.3f}), "
              f"critical recall = {metrics['critical_recall']:.3f}, T = {temperature:.2f}")

    # Non-deep baselines on the same split.
    tr = train_idx
    snap = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=3000))
    snap.fit(np.c_[seq[tr, -1, :], ages[tr]], y[tr])
    snap_m = classification_metrics(y[test_idx], snap.predict_proba(np.c_[seq[test_idx, -1, :], ages[test_idx]]))
    feats = make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=3000))
    feats.fit(trend_features(seq[tr], ages[tr]), y[tr])
    feats_proba = feats.predict_proba(trend_features(seq[test_idx], ages[test_idx]))
    feats_m = classification_metrics(y[test_idx], feats_proba)
    feats_short = classification_metrics(y[test_idx], feats.predict_proba(trend_features(seq[test_idx, -4:], ages[test_idx])))
    report["baselines"] = {
        "snapshot_logreg": {k: snap_m[k] for k in ("accuracy", "macro_f1", "critical_recall")},
        "trend_features_logreg": {**{k: feats_m[k] for k in ("accuracy", "macro_f1", "critical_recall")},
                                  "macro_f1_length_4": feats_short["macro_f1"],
                                  "macro_f1_by_trend": {t: classification_metrics(
                                      y[test_idx][trend[test_idx] == t], feats_proba[trend[test_idx] == t])["macro_f1"]
                                      for t in ("improving", "stable", "deteriorating")}},
    }
    for name, m in report["baselines"].items():
        print(f"  {name}: test macro-F1 = {m['macro_f1']:.3f}, critical recall = {m['critical_recall']:.3f}")

    # Deploy the GRU (main model chosen a priori; LSTM is an ablation).
    model, temperature, proba = deployed["gru"]
    version = f"dl-gru{cfg.hidden}-seed{SEED}"
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "n_features": X.shape[-1], "hidden": cfg.hidden,
                "dropout": cfg.dropout, "temperature": temperature, "normalizer": asdict(norm)}, MODEL_PATH)
    gru = report["models"]["gru"]["test_full_length"]
    META_PATH.write_text(json.dumps({"model_version": version, "seq_len": SEQ_LEN,
                                     "test_metrics": {k: gru[k] for k in ("accuracy", "macro_f1", "critical_recall")}},
                                    indent=2) + "\n")
    report["model_version"] = version
    (out_dir / "dl_report.json").write_text(json.dumps(report, indent=2) + "\n")
    plot_confusion(gru["confusion_matrix"], "DL (GRU, calibrated) – test", out_dir / "dl_confusion.png")
    logits = predict_logits(model, X[test_idx], full)
    plot_reliability({"GRU uncalibrated": (y[test_idx], softmax(logits, 1.0)), "GRU calibrated (T)": (y[test_idx], proba)},
                     out_dir / "dl_reliability.png")
    _plot_learning_curve(out_dir)
    return report


def _plot_learning_curve(out_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax1 = plt.subplots(figsize=(5, 3.4))
    for cell, style in (("gru", "-"), ("lstm", "--")):
        h = json.loads((out_dir / f"{cell}_history.json").read_text())
        ax1.plot([e["epoch"] for e in h], [e["val_macro_f1"] for e in h], style, label=f"{cell.upper()} macro F1 (val)")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Macro F1 (validation)")
    ax1.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "dl_learning_curve.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    run()
