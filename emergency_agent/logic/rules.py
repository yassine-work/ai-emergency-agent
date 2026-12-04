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
    ("R01", "SystolicBP(x,v) & LessEq(v,90) -> LowBloodPressure(x)", "TA systolique ≤ 90 mmHg"),
    ("R02", "OxygenSaturation(x,v) & Less(v,92) -> Hypoxemia(x)", "SpO2 < 92 %"),
    ("R03", "OxygenSaturation(x,v) & Less(v,85) -> SevereHypoxemia(x)", "SpO2 < 85 %"),
    ("R04", "HeartRate(x,v) & Greater(v,110) -> Tachycardia(x)", "FC > 110 /min"),
    ("R05", "Temperature(x,v) & GreaterEq(v,38) -> FebrileState(x)", "T° ≥ 38 °C"),
    ("R06", "RespiratoryRate(x,v) & GreaterEq(v,25) -> Tachypnea(x)", "FR ≥ 25 /min"),
    ("R07", "Age(x,a) & GreaterEq(a,65) -> Elderly(x)", "âge ≥ 65 ans"),
    ("R08", "HasSymptom(x,ChestPain) -> ChestPain(x)", "symptôme douleur thoracique"),
    ("R09", "HasSymptom(x,ShortnessOfBreath) -> Dyspnea(x)", "symptôme dyspnée"),
    # --- symbolic risk rules (R10 and R12 are the statement's examples)
    ("R10", "ChestPain(x) & LowBloodPressure(x) -> HighRisk(x)", "énoncé : douleur thoracique ∧ TA basse"),
    ("R11", "Hypoxemia(x) & Dyspnea(x) -> HighRisk(x)", "hypoxémie avec dyspnée"),
    ("R13", "SevereHypoxemia(x) -> CriticalRisk(x)", "hypoxémie sévère"),
    ("R14", "Tachycardia(x) & Tachypnea(x) & Elderly(x) -> HighRisk(x)", "patient âgé avec FC et FR élevées"),
    ("R15", "FebrileState(x) -> MediumRisk(x)", "fièvre"),
    ("R16", "Tachycardia(x) -> MediumRisk(x)", "tachycardie isolée"),
    ("R17", "Hypoxemia(x) -> MediumRisk(x)", "hypoxémie isolée"),
    # --- integration of learning evidence (statement: DL_Risk(P1,Critical,0.91) -> CriticalRisk(P1))
    ("L01", "DL_Risk(x,Critical,p) & GreaterEq(p,0.7) -> CriticalRisk(x)", "DL : critique avec confiance ≥ 0,7"),
    ("L02", "ML_Risk(x,Critical,p) & GreaterEq(p,0.7) -> CriticalRisk(x)", "ML : critique avec confiance ≥ 0,7"),
    ("L03", "DL_Risk(x,High,p) & GreaterEq(p,0.6) -> HighRisk(x)", "DL : risque élevé avec confiance ≥ 0,6"),
    ("L04", "ML_Risk(x,High,p) & GreaterEq(p,0.6) -> HighRisk(x)", "ML : risque élevé avec confiance ≥ 0,6"),
    ("L05", "ML_Risk(x,Medium,p) & GreaterEq(p,0.6) -> MediumRisk(x)", "ML : risque moyen avec confiance ≥ 0,6"),
    ("L06", "DL_Risk(x,Medium,p) & GreaterEq(p,0.6) -> MediumRisk(x)", "DL : risque moyen avec confiance ≥ 0,6"),
    ("L07", "ML_Risk(x,High,p) & GreaterEq(p,0.5) & ChestPain(x) -> RequiresUrgentEvaluation(x)",
     "énoncé : prédiction ML élevée combinée à la douleur thoracique"),
    # --- hierarchy
    ("H01", "CriticalRisk(x) -> HighRisk(x)", "critique implique élevé"),
    ("H02", "HighRisk(x) -> MediumRisk(x)", "élevé implique moyen"),
    # --- requirements (R12 and R20 are the statement's examples)
    ("R12", "HighRisk(x) -> RequiresUrgentEvaluation(x)", "énoncé : risque élevé → évaluation urgente"),
    ("R20", "CriticalRisk(x) -> RequiresICU(x)", "énoncé : risque critique → lit USI"),
    ("R21", "RequiresUrgentEvaluation(x) -> RequiresDoctor(x)", "évaluation urgente → médecin"),
    ("R22", "MediumRisk(x) -> RequiresDoctor(x)", "risque moyen → médecin"),
    ("R23", "MediumRisk(x) -> RequiresERBed(x)", "risque moyen → lit d'urgence"),
    ("R24", "HighRisk(x) -> RequiresNurse(x)", "risque élevé → infirmier dédié"),
    ("R25", "HighRisk(x) -> RequiresMonitoring(x)", "risque élevé → monitorage"),
    ("R26", "ChestPain(x) & RequiresUrgentEvaluation(x) -> RequiresSpecialist(x,Cardiology)",
     "douleur thoracique urgente → cardiologue"),
    ("R27", "HasSymptom(x,AbdominalPain) -> RequiresExamination(x)", "douleur abdominale → salle d'examen"),
]


def default_rules() -> list[Rule]:
    """Parse and return the domain rule set."""
    return [Rule.parse(rid, text, desc) for rid, text, desc in RULE_SPECS]
