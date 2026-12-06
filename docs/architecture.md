# Architecture and interface contracts

> Educational decision-support simulation: no real medical diagnosis or treatment.

## Decision flow (one agent cycle)

```
Interface (Streamlit / CLI / JSON)
   │  validated input (pydantic) → Event
   ▼
Agent (Block 6) ── perceive(event) → updates HospitalState (Block 1)
   │
   ├─► ML (Block 3) : current snapshot       → Prediction(source="ML") → fact ML_Risk(P, class, p)
   ├─► DL (Block 3) : vital-sign history     → Prediction(source="DL") → fact DL_Risk(P, class, p)
   │
   ├─► KB (Block 2) : perception facts + ML/DL facts + rules
   │                  forward chaining (traces); resolution for queries (trace)
   │                  → Requirement per patient (priority, needs, justification)
   │
   ├─► Search (Block 4) : Requirements + available resources → Allocation (UCS / A*)
   │
   ├─► Planning (Block 5) : Allocation + state → validated STRIPS Plan
   │
   └─► Step-by-step execution (1 action / tick). On each event: update, new prediction for the
       affected patients, new reasoning; if the requirements change or a precondition of a
       remaining action is violated → new search + new plan.
       Each cycle produces a DecisionTrace.
```

## Contracts (module `emergency_agent/contracts/`)

| Contract | Produced by | Consumed by |
|---|---|---|
| `Patient`, `Resource`, `HospitalState` | Interface, Block 1 | All |
| `Event` (`patient_arrival`, `resource_status_change`, `vitals_update`) | Interface, scenarios | Agent |
| `Prediction` → `FactRecord` (`ML_Risk`, `DL_Risk`) | ML, DL | KB |
| `FactRecord` | Block 1 (perception), KB (derived) | KB, UI, traces |
| `Requirement` / `ResourceNeed` | KB (Block 2) | Search |
| `Allocation` (+ `SearchStats`) | Search | Planning, UI |
| `Plan` / `PlanStep` | Planning | Agent (execution), UI |
| `DecisionTrace` | Agent | UI, logs, report |
| `Scenario` | `scripts/build_scenarios.py` | Agent, tests |

The complete JSON schemas are generated in `docs/schemas/` by `scripts/export_schemas.py`.

## Key modelling choices

1. **Derived availability.** A resource stores `operational` (in service or not), never "free".
   `Available(r)` ⇔ `operational(r)` ∧ `r` is assigned to nobody. An inconsistent state (resource
   free *and* assigned) is therefore impossible.
2. **Exclusive resources.** Each resource serves at most one patient at a time. The invariants are
   checked when `HospitalState` is constructed.
3. **Vital-sign history.** `Patient.vitals_history` contains at least one measurement; the last one
   is the current state (used by ML), the full sequence is used by DL. `VitalsRecord.t` is a
   per-patient measurement index, independent of the simulation clock.
4. **Controlled vocabulary.** Symptoms, resource types, specialties and risk levels are
   enumerations: unknown input is rejected by the interface. `to_symbol("chest_pain")` gives the KB
   constant `ChestPain`.
5. **Conclusions are never entered.** The interface and Block 1 only produce facts with the
   `perception` origin. `LowBloodPressure`, `HighRisk`, `RequiresICU`, etc. are *derived* by the
   Block 2 rules from numeric values and ML/DL facts.

## Scenario data

- Scenarios 1 and 2: P1's history follows the assignment's table (Block 3) for t1..t4. The SpO2 at
  t4 is 88 % (instead of 89 %) to match the description of P1 in the assignment ("SpO2 = 88 %").
- Scenario 3: P1 arrives with three stable measurements, **invented for the storyline**, then the
  five rows of the table arrive one by one (measurements 4 to 8). Reason: with only rows t1..t3, both
  models already classify P1 as Critical, because the deterioration is already clear there. No
  change in prediction would then be observable.
- In addition to the resources in the assignment (2 physicians including a cardiologist, 2 emergency
  beds, 1 ICU bed), we model 2 nurses, 1 examination room and 1 monitor, because Block 1 asks us to
  represent nurses and equipment.
