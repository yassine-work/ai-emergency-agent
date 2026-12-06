"""Machine Learning pipeline: feature selection, model comparison, calibration, evaluation.

Methodology (all decisions are taken on the training set; the test set is used
once, for the final report):

1. **Feature selection.** Mutual information of every candidate feature with the
   label is compared with the MI of permuted copies of the *same* feature
   (per-feature permutation test). Only features beating their null are kept.
2. **Model comparison.** Logistic Regression, Decision Tree, Random Forest,
   k-NN and RBF-SVM, each tuned by a small grid search with 5-fold stratified
   cross-validation on macro-F1 (robust to class imbalance).
3. **Imbalance.** ``class_weight='balanced'`` where supported; the effect is
   measured by re-training the selected model without class weights.
4. **Calibration.** The selected model is wrapped in ``CalibratedClassifierCV``
   (isotonic, 5 folds), because its probabilities are compared with thresholds
   by the logical rules (``ML_Risk(x,c,p) & GreaterEq(p,0.6)``).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from emergency_agent.config import GENERATED_DATA_DIR, MODELS_DIR, RESULTS_DIR, SEED, set_global_seed
from emergency_agent.learning.data import load_cohort
from emergency_agent.learning.evaluation import classification_metrics, plot_confusion, plot_reliability
from emergency_agent.learning.features import TABULAR_CANDIDATES
from emergency_agent.learning.ml.predictor import META_PATH, MODEL_PATH

OUT_DIR = RESULTS_DIR / "ml"


def select_features(X: pd.DataFrame, y: np.ndarray, n_permutations: int = 30,
                    seed: int = SEED) -> tuple[list[str], dict[str, float], dict[str, float]]:
    """Keep features whose mutual information with the label beats a per-feature permutation test.

    For each feature, the label-independent null distribution of its MI is
    estimated by permuting that same feature ``n_permutations`` times. The
    feature is kept if its MI exceeds the maximum of these null values
    (one-sided permutation test, p < 1/(n_permutations+1) ≈ 0.03).
    Comparing a feature with its own permutations removes the estimator bias that
    differs between continuous and binary features.
    """
    rng = np.random.default_rng(seed)
    Xi = X.fillna(X.median())
    scores: dict[str, float] = {}
    null_max: dict[str, float] = {}
    for col in Xi.columns:
        values = Xi[[col]].to_numpy()
        discrete = [col.startswith("sym_")]
        scores[col] = float(mutual_info_classif(values, y, discrete_features=discrete, random_state=seed)[0])
        null = [mutual_info_classif(rng.permutation(values), y, discrete_features=discrete, random_state=seed)[0]
                for _ in range(n_permutations)]
        null_max[col] = float(np.max(null))
    selected = [c for c in X.columns if scores[c] > null_max[c]]
    return selected, scores, null_max


def _preprocessor(features: list[str]) -> ColumnTransformer:
    numeric = [f for f in features if not f.startswith("sym_")]
    binary = [f for f in features if f.startswith("sym_")]
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
        ("bin", SimpleImputer(strategy="most_frequent"), binary),
    ])


def candidate_models() -> dict[str, tuple[Any, dict[str, list[Any]]]]:
    """Estimators and their (small) hyper-parameter grids."""
    return {
        "logistic_regression": (LogisticRegression(class_weight="balanced", max_iter=3000),
                                {"clf__C": [0.1, 1.0, 10.0]}),
        "decision_tree": (DecisionTreeClassifier(class_weight="balanced", random_state=SEED),
                          {"clf__max_depth": [4, 6, 8, None], "clf__min_samples_leaf": [1, 10]}),
        # Depth/leaf limits keep the deployed (5-fold calibrated) forest small enough to version.
        "random_forest": (RandomForestClassifier(n_estimators=200, class_weight="balanced_subsample",
                                                 random_state=SEED, n_jobs=-1),
                          {"clf__max_depth": [8, 12, 16], "clf__min_samples_leaf": [2, 4]}),
        "knn": (KNeighborsClassifier(), {"clf__n_neighbors": [5, 15, 31], "clf__weights": ["uniform", "distance"]}),
        # SVC has no native probabilities: Platt scaling via CalibratedClassifierCV (sklearn >= 1.9 recommendation)
        "svm_rbf": (CalibratedClassifierCV(SVC(class_weight="balanced", random_state=SEED), method="sigmoid",
                                           ensemble=False),
                    {"clf__estimator__C": [1.0, 10.0]}),
    }


def information_ceiling(cohort: Any, train_idx: np.ndarray, test_idx: np.ndarray) -> dict[str, float]:
    """Diagnostic only (never deployed): macro-F1 reachable with the *hidden* generator variables.

    ``with_trend`` uses (final severity, drift, age); ``without_trend`` uses (final
    severity, age). The gap shows how much of the label is invisible in a
    single snapshot, i.e. the room left for a sequence model.
    """
    from sklearn.metrics import f1_score

    h = cohort.hidden
    sev = np.clip(h["s0"].to_numpy(), 0, 1)
    out = {}
    for name, X in {"with_trend": np.c_[sev, h["drift"].to_numpy(), cohort.ages],
                    "without_trend": np.c_[sev, cohort.ages]}.items():
        rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=4, random_state=SEED, n_jobs=-1)
        rf.fit(X[train_idx], cohort.labels[train_idx])
        out[name] = float(f1_score(cohort.labels[test_idx], rf.predict(X[test_idx]), average="macro"))
    return out


def run(out_dir: Path = OUT_DIR) -> dict[str, Any]:
    """Execute the full ML experiment, save the deployed model and return the report."""
    set_global_seed(SEED)
    cohort, train_idx, test_idx = load_cohort(GENERATED_DATA_DIR)
    X = cohort.tabular[TABULAR_CANDIDATES]
    y = cohort.labels
    X_tr, X_te, y_tr, y_te = X.iloc[train_idx], X.iloc[test_idx], y[train_idx], y[test_idx]
    trend_te = cohort.hidden["trend"].to_numpy()[test_idx]

    selected, mi_scores, mi_null = select_features(X_tr, y_tr)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    comparison: dict[str, Any] = {}
    fitted: dict[str, Any] = {}
    for name, (est, grid) in candidate_models().items():
        pipe = Pipeline([("prep", _preprocessor(selected)), ("clf", est)])
        t0 = time.perf_counter()
        gs = GridSearchCV(pipe, grid, scoring="f1_macro", cv=cv, n_jobs=-1)
        gs.fit(X_tr[selected], y_tr)
        best_i = gs.best_index_
        test_m = classification_metrics(y_te, gs.best_estimator_.predict_proba(X_te[selected]))
        comparison[name] = {
            "best_params": {k.replace("clf__", "").replace("estimator__", ""): v for k, v in gs.best_params_.items()},
            "cv_macro_f1_mean": float(gs.cv_results_["mean_test_score"][best_i]),
            "cv_macro_f1_std": float(gs.cv_results_["std_test_score"][best_i]),
            "test_macro_f1": test_m["macro_f1"],
            "test_accuracy": test_m["accuracy"],
            "test_critical_recall": test_m["critical_recall"],
            "fit_seconds": round(time.perf_counter() - t0, 2),
        }
        fitted[name] = gs.best_estimator_
        print(f"  {name:<20} CV macro-F1 = {comparison[name]['cv_macro_f1_mean']:.3f} "
              f"± {comparison[name]['cv_macro_f1_std']:.3f}   test macro-F1 = {test_m['macro_f1']:.3f}")

    best_name = max(comparison, key=lambda n: comparison[n]["cv_macro_f1_mean"])  # chosen on CV, not on test
    best = fitted[best_name]
    uncal_test = classification_metrics(y_te, best.predict_proba(X_te[selected]))

    # Imbalance ablation: same model and hyper-parameters, no class weights.
    unweighted = clone(best)
    if "class_weight" in unweighted.named_steps["clf"].get_params():
        unweighted.set_params(clf__class_weight=None)
        unweighted.fit(X_tr[selected], y_tr)
        unweighted_test = classification_metrics(y_te, unweighted.predict_proba(X_te[selected]))
    else:
        unweighted_test = None

    calibrated = CalibratedClassifierCV(clone(best), method="isotonic", cv=cv)
    calibrated.fit(X_tr[selected], y_tr)
    proba_cal = calibrated.predict_proba(X_te[selected])
    cal_test = classification_metrics(y_te, proba_cal)

    by_trend = {t: classification_metrics(y_te[trend_te == t], proba_cal[trend_te == t])["macro_f1"]
                for t in ("improving", "stable", "deteriorating")}

    ceiling = information_ceiling(cohort, train_idx, test_idx)

    version = f"ml-{best_name}-calibrated-seed{SEED}"
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(calibrated, MODEL_PATH, compress=3)
    report: dict[str, Any] = {
        "model_version": version,
        "selected_model": best_name,
        "features": selected,
        "feature_selection": {"mi": mi_scores, "permutation_null_max": mi_null,
                              "dropped": [c for c in TABULAR_CANDIDATES if c not in selected]},
        "comparison": comparison,
        "test_uncalibrated": uncal_test,
        "test_calibrated": cal_test,
        "test_without_class_weights": unweighted_test,
        "test_macro_f1_by_trend": by_trend,
        "information_ceiling": ceiling,
        "n_train": int(len(train_idx)),
        "n_test": int(len(test_idx)),
        "seed": SEED,
    }
    META_PATH.write_text(json.dumps({"model_version": version, "features": selected,
                                     "test_metrics": {k: cal_test[k] for k in ("accuracy", "macro_f1", "critical_recall")}},
                                    indent=2) + "\n")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "ml_report.json").write_text(json.dumps(report, indent=2) + "\n")
    plot_confusion(cal_test["confusion_matrix"], f"ML ({best_name}, calibrated) – test", out_dir / "ml_confusion.png")
    plot_reliability({"uncalibrated": (y_te, best.predict_proba(X_te[selected])), "calibrated (isotonic)": (y_te, proba_cal)},
                     out_dir / "ml_reliability.png")
    return report


if __name__ == "__main__":
    r = run()
    print(f"selected: {r['selected_model']} | features dropped: {r['feature_selection']['dropped']}")
    c = r["test_calibrated"]
    print(f"test (calibrated): acc={c['accuracy']:.3f} macroF1={c['macro_f1']:.3f} "
          f"critical recall={c['critical_recall']:.3f} ECE={c['ece']:.3f}")
