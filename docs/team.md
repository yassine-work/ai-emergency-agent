# Division of work: team of 4

> **To be confirmed with the teacher**: the assignment says "Teams of 5 or 6 students". The team went
> from 5 to 4 members; the split below replaces the one from Phase 0.

Estimated workload in points (≈ 100 in total, ≈ 25 per member). Each member writes the report
chapter for their scope, presents their part and prepares their defense questions
(`docs/defense/questions_answers.md`).

| Member | Technical scope | Cross-cutting role | ≈ pts |
|---|---|---|---|
| **E1** — Oussama LEJMI | Block 1 (state, events, state → facts, objectives) + Block 6 (orchestrator) + Streamlit/CLI interface | architecture, contracts, integration; **runs the demonstration and plan B** | 25 |
| **E2** — Wissem MEKKI | Block 2 (unification, KB, forward chaining, resolution, rules) + **Block 5** (STRIPS, planner, validator, execution) + scenario files | test lead | 27 |
| **E3** — Raef FAHEM | **All of Block 3**: data generator, ML (selection, comparison, calibration) and DL (GRU, LSTM, baselines) | data documentation | 25 |
| **E4** — Yassine TRABELSI | Block 4 (formulation, UCS, A*, heuristic) + experiments (`search_comparison`, `threshold_sensitivity`) | **slides**, **report compilation** | 23 |

## What changed compared with the team of 5

| Former scope | Before | Now | Why |
|---|---|---|---|
| Block 3 DL | E4 | **E3** | Block 3 of the assignment (ML + DL) has a single owner; ML and DL share the same data |
| Block 4 search | E5 | **E4** | – |
| Block 5 planning | E5 | **E2** | STRIPS = logical facts (preconditions/effects): a natural continuation of Block 2 |
| Timed demo, plan B | E4 | **E1** | E1 knows the interface and the orchestrator |
| Slides | E4 | **E4** (new E4 = former E5) | – |
| Report compilation | E3 | **E4** | E3 now owns all of Block 3 |

## Speaking order at the defense

E1 (problem, architecture, Blocks 1/6) → E2 (logic) → E3 (data, ML, DL) → E4 (search, sensitivity)
→ E2 (planning) → E1 + E3 (demonstration) → E1 (conclusion). Timed details: `docs/defense/demo_script.md`.

## Recommended working rule

Each member must be able to re-explain every line of their module: the defense questions are
individual.
