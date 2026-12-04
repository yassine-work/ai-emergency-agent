"""Build the three demonstration scenarios as validated JSON files.

The reference hospital and patients P1/P2/P3 follow the "Complete end-to-end
example" of the project statement: three patients, two doctors, two emergency
beds and a single ICU bed. Nurses, an examination room and a monitor are added
because Block 1 asks the representation to cover them.

Run:  python scripts/build_scenarios.py
"""

from __future__ import annotations

import json
from pathlib import Path

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import (
    HospitalState,
    Patient,
    PatientArrival,
    Resource,
    ResourceKind,
    ResourceStatusChange,
    Scenario,
    Specialty,
    Symptom,
    VitalsRecord,
    VitalsUpdate,
)


def rec(t: int, hr: float, sbp: float, spo2: float, temp: float, rr: float) -> VitalsRecord:
    """Shorthand for one vital-signs record."""
    return VitalsRecord(t=t, heart_rate=hr, systolic_bp=sbp, spo2=spo2, temperature=temp, respiratory_rate=rr)


def reference_resources() -> list[Resource]:
    """Resources of the statement's example (+ nurses, exam room, monitor)."""
    return [
        Resource(id="D1", kind=ResourceKind.DOCTOR, specialty=Specialty.CARDIOLOGY),
        Resource(id="D2", kind=ResourceKind.DOCTOR, specialty=Specialty.GENERAL),
        Resource(id="N1", kind=ResourceKind.NURSE),
        Resource(id="N2", kind=ResourceKind.NURSE),
        Resource(id="ER1", kind=ResourceKind.ER_BED),
        Resource(id="ER2", kind=ResourceKind.ER_BED),
        Resource(id="ICU1", kind=ResourceKind.ICU_BED),
        Resource(id="EX1", kind=ResourceKind.EXAM_ROOM),
        Resource(id="MON1", kind=ResourceKind.MONITOR),
    ]


# P1 history = the statement's table (Block 3), records t1..t4. The statement's
# patient description gives SpO2 = 88 %, so t4 uses 88 (table: 89).
P1_TABLE = [
    rec(1, 105, 110, 95, 38.4, 22),
    rec(2, 112, 105, 93, 38.7, 23),
    rec(3, 118, 98, 91, 38.9, 25),
    rec(4, 125, 90, 88, 39.0, 26),
]


def patient_p1(history: list[VitalsRecord], symptoms: list[Symptom]) -> Patient:
    """P1: 72 years old, cardio-respiratory presentation."""
    return Patient(id="P1", age=72, arrival_time=0, symptoms=symptoms, vitals_history=history)


def patient_p2() -> Patient:
    """P2: 45 years old, moderate fever, relatively stable vitals."""
    return Patient(
        id="P2", age=45, arrival_time=0, symptoms=[Symptom.FEVER, Symptom.COUGH],
        vitals_history=[rec(1, 94, 124, 97, 38.3, 18), rec(2, 92, 126, 97, 38.4, 18), rec(3, 93, 125, 97, 38.4, 17)],
    )


def patient_p3() -> Patient:
    """P3: 30 years old, abdominal pain, stable vitals."""
    return Patient(
        id="P3", age=30, arrival_time=0, symptoms=[Symptom.ABDOMINAL_PAIN],
        vitals_history=[rec(1, 86, 121, 99, 37.0, 16), rec(2, 84, 120, 99, 37.1, 16), rec(3, 85, 119, 99, 37.0, 15)],
    )


def patient_p4() -> Patient:
    """P4: second critical patient arriving during scenario 2 (rapid respiratory deterioration)."""
    return Patient(
        id="P4", age=66, arrival_time=2, symptoms=[Symptom.SHORTNESS_OF_BREATH, Symptom.CONFUSION],
        vitals_history=[
            rec(1, 118, 100, 90, 38.6, 26), rec(2, 126, 94, 88, 38.8, 28),
            rec(3, 133, 88, 86, 39.0, 30), rec(4, 140, 82, 84, 39.2, 32),
        ],
    )


def scenario_1() -> Scenario:
    """Complete end-to-end scenario of the statement (no environment change)."""
    state = HospitalState(
        time=0,
        patients=[patient_p1(P1_TABLE, [Symptom.CHEST_PAIN, Symptom.SHORTNESS_OF_BREATH]), patient_p2(), patient_p3()],
        resources=reference_resources(),
    )
    return Scenario(
        name="s1_reference",
        description="Scénario de référence de l'énoncé : P1 (72 ans, douleur thoracique, dyspnée, TA basse, "
        "SpO2 88 %), P2 (45 ans, fièvre modérée, stable), P3 (30 ans, douleur abdominale, stable) ; "
        "2 médecins, 2 lits d'urgence, 1 lit USI.",
        initial_state=state,
        notes=["P1 history = statement table t1..t4, with SpO2(t4)=88 to match the patient description."],
    )


def scenario_2() -> Scenario:
    """Dynamic scenario: a second critical patient arrives, then the ICU bed goes out of service."""
    base = scenario_1().initial_state
    return Scenario(
        name="s2_new_critical_icu_down",
        description="Scénario dynamique : pendant l'exécution du plan, un second patient critique (P4) arrive, "
        "puis le lit USI ICU1 devient indisponible. L'agent doit détecter que son plan est obsolète, "
        "raisonner à nouveau, rechercher une nouvelle allocation et replanifier.",
        initial_state=base,
        events=[
            PatientArrival(time=2, patient=patient_p4(), description="Arrivée d'un second patient critique P4"),
            ResourceStatusChange(time=4, resource_id="ICU1", operational=False,
                                 description="Le lit USI ICU1 devient indisponible (panne / nettoyage)"),
        ],
    )


# Scenario 3: P1 first looks stable (three stable records, *invented for the
# narrative*), then the five rows t1..t5 of the statement table arrive one by one
# as new measurements (indices 4..8). SpO2 of row t4 is 88 as in scenario 1.
P1_STABLE = [
    rec(1, 96, 118, 96, 37.9, 19),
    rec(2, 98, 117, 96, 38.0, 19),
    rec(3, 97, 118, 96, 38.1, 20),
]
P1_TABLE_AS_UPDATES = [
    rec(4, 105, 110, 95, 38.4, 22),
    rec(5, 112, 105, 93, 38.7, 23),
    rec(6, 118, 98, 91, 38.9, 25),
    rec(7, 125, 90, 88, 39.0, 26),
    rec(8, 132, 84, 87, 39.1, 28),
]


def scenario_3() -> Scenario:
    """Dynamic scenario: P1 is stable at first, then deteriorates following the statement table."""
    state = HospitalState(
        time=0,
        patients=[patient_p1(P1_STABLE, [Symptom.CHEST_PAIN]), patient_p2(), patient_p3()],
        resources=reference_resources(),
    )
    events = []
    for k, record in enumerate(P1_TABLE_AS_UPDATES, start=1):
        new_symptoms = [Symptom.SHORTNESS_OF_BREATH] if record.t == 7 else []
        label = f"ligne t{k} du tableau de l'énoncé"
        events.append(VitalsUpdate(time=k, patient_id="P1", record=record, new_symptoms=new_symptoms,
                                   description=f"Nouvelle mesure de P1 ({label})"
                                   + (" et apparition d'une dyspnée" if new_symptoms else "")))
    return Scenario(
        name="s3_p1_deterioration",
        description="Scénario dynamique : P1 (72 ans, douleur thoracique) arrive avec trois mesures stables. "
        "Les cinq mesures du tableau de l'énoncé arrivent ensuite une à une (dégradation progressive, puis "
        "dyspnée). À chaque mesure, les modèles ML/DL sont réévalués, la KB est mise à jour et l'agent "
        "replanifie si les besoins en ressources changent.",
        initial_state=state,
        events=events,
        notes=["The three initial stable records of P1 are invented for the narrative.",
               "Records 4..8 are rows t1..t5 of the statement table (SpO2 of row t4 set to 88)."],
    )


def main(out_dir: Path = SCENARIOS_DIR) -> list[Path]:
    """Write every scenario to ``out_dir`` and return the written paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for sc in (scenario_1(), scenario_2(), scenario_3()):
        path = out_dir / f"{sc.name}.json"
        path.write_text(json.dumps(sc.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


if __name__ == "__main__":
    for p in main():
        print(f"written {p}")
