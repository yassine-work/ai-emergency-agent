"""Sensitivity of the agent's ICU decision to the confidence threshold of rules L01/L02.

Rules L01 and L02 turn a learning prediction into ``CriticalRisk(x)`` when
``DL_Risk(x,Critical,p)`` (resp. ``ML_Risk``) holds with ``p >= tau``. The
report uses ``tau = 0.7``. This experiment varies ``tau`` and measures, on the
1 200 held-out test patients, the decision that matters downstream:
``RequiresICU(x)`` derived by the full knowledge base (symbolic rules + ML + DL
evidence), compared with the true (simulated) label ``Critical``.

It also replays scenario 3 for each threshold and reports the time step at which
the agent first requires the ICU for P1.

Notes
-----
* Patients are rebuilt from the full sequences (no missing values), so the ML
  input differs slightly from the tabular test set used in ``ml/train.py``.
* Vital signs are clipped to the contract's physiological bounds before
  validation (a handful of simulated values fall outside them).

Run:  python experiments/threshold_sensitivity.py   ->  results/sensitivity/
"""

from __future__ import annotations

import json

import numpy as np

from emergency_agent.config import GENERATED_DATA_DIR, RESULTS_DIR, SCENARIOS_DIR, set_global_seed
from emergency_agent.contracts import FactOrigin, HospitalState, Patient, Symptom, VitalsRecord, load_scenario
from emergency_agent.environment import state_to_facts
from emergency_agent.learning.data.generator import VITALS, load_cohort
from emergency_agent.learning.dl import DLRiskPredictor
from emergency_agent.learning.ml import MLRiskPredictor
from emergency_agent.logic import KnowledgeBase, Rule
from emergency_agent.logic.kb import record_to_atom
from emergency_agent.logic.rules import RULE_SPECS
from emergency_agent.agent import EmergencyAgent

THRESHOLDS = [0.5, 0.6, 0.7, 0.8, 0.9]
BOUNDS = {"heart_rate": (20, 250), "systolic_bp": (40, 260), "spo2": (50, 100), "temperature": (30, 45),
          "respiratory_rate": (4, 70)}
OUT = RESULTS_DIR / "sensitivity"


def rules_with_threshold(tau: float, sources: tuple[str, ...] = ("L01", "L02")) -> list[Rule]:
    """Default rule base with the confidence threshold of the given rules set to ``tau``.

    Rules of ``("L01", "L02")`` that are *not* in ``sources`` are removed, which
    gives the ML-only / DL-only ablations.
    """
    out = []
    for rid, text, desc in RULE_SPECS:
        if rid in ("L01", "L02"):
            if rid not in sources:
                continue
            text = text.replace("GreaterEq(p,0.7)", f"GreaterEq(p,{tau})")
        out.append(Rule.parse(rid, text, desc))
    return out


def test_patients() -> tuple[list[Patient], np.ndarray]:
    """Rebuild the held-out test patients as contract objects (ids T<index>)."""
    cohort, _, test_idx = load_cohort(GENERATED_DATA_DIR)
    tab = cohort.tabular
    patients = []
    for i in test_idx:
        row = tab.iloc[i]
        records = []
        for t, values in enumerate(cohort.sequences[i]):
            v = {k: float(np.clip(values[j], *BOUNDS[k])) for j, k in enumerate(VITALS)}
            records.append(VitalsRecord(t=t + 1, **v))
        symptoms = [s for s in Symptom if row[f"sym_{s.value}"] == 1]
        patients.append(Patient(id=f"T{i}", age=int(cohort.ages[i]), symptoms=symptoms, vitals_history=records))
    return patients, cohort.labels[test_idx]


def icu_decisions(patients: list[Patient], evidence: list, rules: list[Rule]) -> np.ndarray:
    """Boolean array: does the KB derive RequiresICU for each patient?"""
    kb = KnowledgeBase(rules=rules)
    kb.tell_records(state_to_facts(HospitalState(patients=patients)))
    for pred in evidence:
        kb.tell(record_to_atom(pred.to_fact()), FactOrigin.ML if pred.source == "ML" else FactOrigin.DL)
    kb.infer()
    return np.array([kb.holds(f"RequiresICU({p.id})") for p in patients])


def metrics(decided: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    critical = labels == 3
    tp = int((decided & critical).sum())
    return {
        "icu_rate": round(float(decided.mean()), 4),
        "critical_recall": round(tp / max(int(critical.sum()), 1), 4),
        "precision": round(tp / max(int(decided.sum()), 1), 4),
        "false_alarms_low_medium": int((decided & (labels <= 1)).sum()),
        "n_icu": int(decided.sum()),
    }


def scenario3_trigger(tau: float) -> int | None:
    """Time step of the first deliberation in which P1 requires the ICU (scenario 3)."""
    sc = load_scenario(SCENARIOS_DIR / "s3_p1_deterioration.json")
    agent = EmergencyAgent.with_trained_models(sc.initial_state, kb=KnowledgeBase(rules=rules_with_threshold(tau)))
    agent.start()
    agent.run(list(sc.events))
    for trace in agent.traces:
        for req in trace.requirements:
            if req.patient_id == "P1" and any(n.kind.value == "icu_bed" for n in req.needs):
                return trace.time
    return None


def run() -> dict:
    set_global_seed()
    patients, labels = test_patients()
    ml_preds = MLRiskPredictor.load().predict(patients)
    dl_preds = DLRiskPredictor.load().predict(patients)
    report: dict = {"thresholds": THRESHOLDS, "n_test": len(patients), "n_critical": int((labels == 3).sum()),
                    "combined": {}, "ml_only": {}, "dl_only": {}, "scenario3_icu_time": {}}
    for tau in THRESHOLDS:
        report["combined"][str(tau)] = metrics(icu_decisions(patients, ml_preds + dl_preds, rules_with_threshold(tau)), labels)
        report["ml_only"][str(tau)] = metrics(icu_decisions(patients, ml_preds, rules_with_threshold(tau, ("L02",))), labels)
        report["dl_only"][str(tau)] = metrics(icu_decisions(patients, dl_preds, rules_with_threshold(tau, ("L01",))), labels)
        report["scenario3_icu_time"][str(tau)] = scenario3_trigger(tau)
    report["rules_only"] = metrics(icu_decisions(patients, [], rules_with_threshold(0.7, ())), labels)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "threshold_sensitivity.json").write_text(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    r = run()
    print(f"{r['n_test']} test patients, {r['n_critical']} Critical")
    print(f"rules only (no learning evidence): {r['rules_only']}")
    for name in ("combined", "ml_only", "dl_only"):
        print(f"--- {name}")
        for tau in THRESHOLDS:
            print(f"  tau={tau}: {r[name][str(tau)]}")
    print("scenario 3, first ICU requirement for P1 at t =", r["scenario3_icu_time"])
