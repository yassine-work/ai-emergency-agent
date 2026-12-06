"""Domain rules of the simulated emergency department (Horn clauses).

Thresholds are *educational* and loosely inspired by early-warning scores
(NEWS2 / qSOFA style); they are not clinical guidance.

Design principles
-----------------
* Vital-sign interpretation stays inside the logic via built-in comparisons.
* Learning evidence enters through ``ML_Risk(x, class, p)`` and
  ``DL_Risk(x, class, p)``. A confidence threshold turns it into symbolic risk.
* Safety-first fusion: a risk level is concluded if *either* the symbolic
  rules or a sufficiently confident model support it. Disagreement therefore
  resolves towards the more severe level.
* Hierarchy: ``CriticalRisk -> HighRisk -> MediumRisk``. The patient priority
  is the highest level derived.
* Only ``SevereHypoxemia`` makes a patient critical without learning
  evidence. In the reference scenario the Critical level of P1 must come
  from the DL/ML evidence, as in the statement.
"""

from __future__ import annotations

from .kb import Rule

# (id, rule, description)
RULE_SPECS: list[tuple[str, str, str]] = [
    # --- interpretation of observations
    ("R01", "SystolicBP(x,v) & LessEq(v,90) -> LowBloodPressure(x)", "systolic BP ≤ 90 mmHg"),
    ("R02", "OxygenSaturation(x,v) & Less(v,92) -> Hypoxemia(x)", "SpO2 < 92 %"),
    ("R03", "OxygenSaturation(x,v) & Less(v,85) -> SevereHypoxemia(x)", "SpO2 < 85 %"),
    ("R04", "HeartRate(x,v) & Greater(v,110) -> Tachycardia(x)", "HR > 110 /min"),
    ("R05", "Temperature(x,v) & GreaterEq(v,38) -> FebrileState(x)", "temperature ≥ 38 °C"),
    ("R06", "RespiratoryRate(x,v) & GreaterEq(v,25) -> Tachypnea(x)", "RR ≥ 25 /min"),
    ("R07", "Age(x,a) & GreaterEq(a,65) -> Elderly(x)", "age ≥ 65 years"),
    ("R08", "HasSymptom(x,ChestPain) -> ChestPain(x)", "chest pain symptom"),
    ("R09", "HasSymptom(x,ShortnessOfBreath) -> Dyspnea(x)", "shortness of breath symptom"),
    # --- symbolic risk rules (R10 and R12 are the statement's examples)
    ("R10", "ChestPain(x) & LowBloodPressure(x) -> HighRisk(x)", "assignment: chest pain ∧ low BP"),
    ("R11", "Hypoxemia(x) & Dyspnea(x) -> HighRisk(x)", "hypoxemia with shortness of breath"),
    ("R13", "SevereHypoxemia(x) -> CriticalRisk(x)", "severe hypoxemia"),
    ("R14", "Tachycardia(x) & Tachypnea(x) & Elderly(x) -> HighRisk(x)", "elderly patient with high HR and RR"),
    ("R15", "FebrileState(x) -> MediumRisk(x)", "fever"),
    ("R16", "Tachycardia(x) -> MediumRisk(x)", "isolated tachycardia"),
    ("R17", "Hypoxemia(x) -> MediumRisk(x)", "isolated hypoxemia"),
    # --- integration of learning evidence (statement: DL_Risk(P1,Critical,0.91) -> CriticalRisk(P1))
    ("L01", "DL_Risk(x,Critical,p) & GreaterEq(p,0.7) -> CriticalRisk(x)", "DL: critical with confidence ≥ 0.7"),
    ("L02", "ML_Risk(x,Critical,p) & GreaterEq(p,0.7) -> CriticalRisk(x)", "ML: critical with confidence ≥ 0.7"),
    ("L03", "DL_Risk(x,High,p) & GreaterEq(p,0.6) -> HighRisk(x)", "DL: high risk with confidence ≥ 0.6"),
    ("L04", "ML_Risk(x,High,p) & GreaterEq(p,0.6) -> HighRisk(x)", "ML: high risk with confidence ≥ 0.6"),
    ("L05", "ML_Risk(x,Medium,p) & GreaterEq(p,0.6) -> MediumRisk(x)", "ML: medium risk with confidence ≥ 0.6"),
    ("L06", "DL_Risk(x,Medium,p) & GreaterEq(p,0.6) -> MediumRisk(x)", "DL: medium risk with confidence ≥ 0.6"),
    ("L07", "ML_Risk(x,High,p) & GreaterEq(p,0.5) & ChestPain(x) -> RequiresUrgentEvaluation(x)",
     "assignment: high ML prediction combined with chest pain"),
    # --- hierarchy
    ("H01", "CriticalRisk(x) -> HighRisk(x)", "critical implies high"),
    ("H02", "HighRisk(x) -> MediumRisk(x)", "high implies medium"),
    # --- requirements (R12 and R20 are the statement's examples)
    ("R12", "HighRisk(x) -> RequiresUrgentEvaluation(x)", "assignment: high risk → urgent evaluation"),
    ("R20", "CriticalRisk(x) -> RequiresICU(x)", "assignment: critical risk → ICU bed"),
    ("R21", "RequiresUrgentEvaluation(x) -> RequiresDoctor(x)", "urgent evaluation → physician"),
    ("R22", "MediumRisk(x) -> RequiresDoctor(x)", "medium risk → physician"),
    ("R23", "MediumRisk(x) -> RequiresERBed(x)", "medium risk → emergency bed"),
    ("R24", "HighRisk(x) -> RequiresNurse(x)", "high risk → dedicated nurse"),
    ("R25", "HighRisk(x) -> RequiresMonitoring(x)", "high risk → monitoring"),
    ("R26", "ChestPain(x) & RequiresUrgentEvaluation(x) -> RequiresSpecialist(x,Cardiology)",
     "urgent chest pain → cardiologist"),
    ("R27", "HasSymptom(x,AbdominalPain) -> RequiresExamination(x)", "abdominal pain → examination room"),
]


def default_rules() -> list[Rule]:
    """Parse and return the domain rule set."""
    return [Rule.parse(rid, text, desc) for rid, text, desc in RULE_SPECS]
