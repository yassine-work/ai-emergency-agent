# Timed demonstration script (driver: E1 Oussama LEJMI; commentary on the ML/DL predictions: E3 Raef FAHEM)

> Educational decision-support simulation: no real medical diagnosis or treatment. Simulated data.

Total demonstration time: **7 minutes**, within a defense of about 20 minutes (slides, then demo, then questions).

## Preparation (the day before, then 10 minutes before)

| Check | Command | Expected result |
|---|---|---|
| Environment | `source .venv/bin/activate && pytest -q` | `111 passed` |
| Interface | `streamlit run emergency_agent/interface/streamlit_app.py` | page open, disclaimer banner visible |
| Plan B ready | `ls results/scenarios/*.log` | 3 logs (s1, s2, s3) |
| Backup terminal | second terminal open at the repository root, enlarged font | – |

- Open the browser tab **before** the defense (the first load takes about 10 s, while the models load).
- Browser zoom at 125 %. Turn off notifications.
- In the sidebar, keep **A\*** as the algorithm.

## Run-through

### 0:00 – 2:00 · Scenario 1: reference case from the assignment (`s1_reference.json`)

1. Select `s1_reference.json`, then click **Load / reset**.
2. **State & input** tab: "P1, 72 years old, chest pain, shortness of breath, SBP 90, SpO2 88 %; 2 physicians, 2 beds, 1 ICU bed."
3. **ML/DL predictions** tab: "The DL model sees the sequence: `DL_Risk(P1,Critical,0.99)`. The ML model sees the snapshot: `ML_Risk(P1,Critical,0.89)`. These are evidence, not decisions."
4. **Knowledge base** tab: in the query field, type `RequiresICU(P1)`. Read out the 3 resolution steps (C15 + C14, then C16 + C12, then C18 + C1, and finally □).
5. **Search** tab: "P1 ← ICU1, D1 cardiologist, N1; P2 ← ER1, D2; P3 ← EX1." Click **Compare UCS / A\* / greedy on the current state**: same cost, A\* expands fewer states.
6. **Plan** tab: 13 actions, P1's first. Show the preconditions of `ReserveICUBed`.

### 2:00 – 5:00 · Scenario 2: new critical patient, then ICU failure

1. Select `s2_new_critical_icu_down.json`, then **Load / reset**.
2. Click **Next action** twice (ReserveICUBed, then AssignDoctor).
3. Click **Trigger next event** (P4 arrives). The blue banner shows "Replanning: the requirements derived by the KB have changed".
   - **Search** tab: P1 keeps ICU1 (continuity of care); P4 gets ER1 + MON1 in **degraded mode**; warning "P2: physician need unmet".
4. Click **Next action** twice, then **Trigger next event** (ICU1 out of service).
   - The banner shows two triggers: resource ICU1 has changed, **and** the remaining plan is invalid (`StartICUMonitoring(P1)` requires `InICU(P1)`).
   - **Plan** tab: new validated plan. **Log** tab: the 3 cycles with their triggers.
5. Key sentence: "The agent does not carry on with an obsolete plan: it detects it with the validator, and every shortfall is reported."

### 5:00 – 7:00 · Scenario 3: progressive deterioration of P1

1. Select `s3_p1_deterioration.json`, then **Load / reset**. P1 is stable at first (Medium: emergency bed + physician).
2. Alternate **Next action** and **Trigger next event**:
   - t1: ML High 0.52 + chest pain, so rule L07 (from the assignment) triggers urgency and the cardiologist; replanning;
   - t2: DL 0.96 ≥ 0.7, so `CriticalRisk(P1)` then `RequiresICU(P1)`; the plan starts with `VacateBed(P1,ER1)`;
   - t3: ML 0.78, requirements unchanged: "continuing the current plan".
3. Key sentence: "The DL model triggered ICU one measurement before the ML model, but it was the ML model that had triggered the urgent evaluation. Neither is enough on its own."
4. Optional, if 30 s remain: **Resource availability** form, take D2 out of service and show the immediate replanning.

## Plan B (if the interface does not start or freezes)

1. **Terminal, live** (2 to 3 s per scenario):
   ```bash
   python -m emergency_agent.interface.cli run scenarios/s1_reference.json --short
   python -m emergency_agent.interface.cli run scenarios/s2_new_critical_icu_down.json --short
   python -m emergency_agent.interface.cli prove scenarios/s1_reference.json "RequiresICU(x)"
   ```
2. **If Python itself fails**: open the saved logs, produced by `python scripts/run_scenarios.py`:
   - `results/scenarios/s1_reference.log` (104 lines): resolution proof, allocation, plan;
   - `results/scenarios/s2_new_critical_icu_down.log` (289 lines): cycles 2 and 3, lines containing "trigger:";
   - `results/scenarios/s3_p1_deterioration.log` (186 lines): lines "[CHANGE t=…]" and "[DECISION]".
3. **If no machine works**: slides 14 to 16 contain the real numbers of the three scenarios.

Shortcut for navigating the logs: `grep -n "CYCLE\|trigger\|←\|⚠" results/scenarios/s2_new_critical_icu_down.log`.

## Speaking order during the defense (team of 4, ≈ 24 min)

| Time | Who | Slides |
|---|---|---|
| 0:00 – 3:30 | E1 (Oussama LEJMI) | 1–4 (problem, architecture, cycle, Block 1) |
| 3:30 – 6:30 | E2 (Wissem MEKKI) | 5–6 (logic, resolution) |
| 6:30 – 11:30 | E3 (Raef FAHEM) | 7–10 (data, ML, DL, GRU versus LSTM) |
| 11:30 – 14:00 | E4 (Yassine TRABELSI) | 11–12 (search, threshold sensitivity) |
| 14:00 – 15:30 | E2 (Wissem MEKKI) | 13 (STRIPS planning) |
| 15:30 – 22:30 | E1 (Oussama LEJMI, driver) + E3 (Raef FAHEM) | 14–16 + live demonstration (E3 comments on the predictions and scenario 3) |
| 22:30 – 23:30 | E1 (Oussama LEJMI) | 17–18 (limitations, conclusion) |

Each member speaks about 5 to 7 minutes in total. E2 speaks twice (logic, then planning) to keep the
logical order of the blocks: search (E4) before planning (E2).
