# Final compliance checklist and critical review

> Educational decision-support simulation: no real medical diagnosis or treatment.

## 1. Required deliverables

| Deliverable | Location | Status |
|---|---|---|
| A. Runnable repository: one package per block, orchestrator, interface, data, scripts, models, experiments | `emergency_agent/`, `scripts/`, `experiments/`, `models/`, `results/` | ✅ 111 tests pass; README in 3 commands |
| B. LaTeX report of 25 to 35 pages, Overleaf | `docs/report/` (`main.pdf`: 33 pages, pdfLaTeX) | ✅ |
| C. Slides, about 15 to 20 | `docs/presentation/defense.pptx` (18 slides, generator `build_slides.js`) | ✅ architecture, one part per member, demo slide, disclaimer |
| D. 3 scenarios, timed script, plan B | `scenarios/*.json`, `docs/defense/demo_script.md`, `results/scenarios/*.log` | ✅ |
| E. 10 questions and answers per member (team of 4) | `docs/defense/questions_answers.md`, split in `docs/team.md` | ✅ |
| F. Checklist and critical review | this file; detailed matrix in appendix A of the report | ✅ |

## 2. Requirements of the assignment (condensed view)

The complete matrix, requirement by requirement (code, test, section), is in **appendix A of the report**.

| Requirement | Where | Evidence |
|---|---|---|
| Entities, state, dynamic update (B1) | `environment/`, `contracts/` | `test_environment` |
| Structured interface converted into facts (B1) | `interface/streamlit_app.py`, `interface/cli.py`, JSON | `test_interface` |
| KB, conclusions derived and not inserted (B2) | `logic/kb.py`, `logic/rules.py` | `test_derived_facts_cannot_be_told` |
| Unification, deduction with traces, resolution of `RequiresICU(P1)?` (B2) | `logic/unify.py`, `kb.py`, `resolution.py` | `test_unification_*`, `test_resolution_*` |
| `DL_Risk` / `ML_Risk` in the KB (B2, B3) | rules L01 to L07 | `test_dl_evidence_leads_to_icu` |
| ML: preparation, selection, split, comparison, evaluation (B3) | `learning/ml/train.py`, `results/ml/` | report, ch. 5 |
| Temporal DL, role distinct from ML (B3) | `learning/dl/`, `results/dl/` | report, ch. 6 and 10.3 |
| Search formulation, UCS and A*, justified heuristic, comparison (B4) | `search/`, `experiments/search_comparison.py` | `test_heuristic_is_admissible_and_consistent` |
| STRIPS actions, valid plan, search/planning distinction (B5) | `planning/` | `test_reference_plan_is_valid_and_ordered` |
| Integrated agent, no isolated decision (B6) | `agent/orchestrator.py` | `test_without_learning_evidence_no_icu` |
| Complete scenario + dynamic scenario (B6) | `scenarios/s1`, `s2`, `s3` | `test_scenario_*` |
| Simulation disclaimer | interface, CLI, logs, report, slides | `test_interface` |

## 3. Quality rules we set for ourselves

| Rule | Check |
|---|---|
| Honest results, no invented numbers | every number in the report and slides was copied from `results/*.json` or the logs, then re-checked |
| Reproducible synthetic data, declared limitations | seed 42, `docs/data.md`, report 5.1 and 11.1 |
| Unification, resolution, deduction written by us, with traces | `logic/` with no external dependency |
| No isolated component | Prediction → Requirement → Allocation → Plan flow, tested end to end |
| Typing, docstrings, pytest, seeds, pinned `requirements.txt`, README < 5 commands | ✅ |
| Report consistent with the code | proofread against the code, with corrections (see § 5) |

---

## 4. Critical review (from the point of view of a demanding examiner)

Questions a strict jury may ask, ordered from most to least serious, with our honest position.

### Substantive weaknesses

1. **"Your models learn your own generator."** True. ML and DL performance measures the ability to recover a known structure, not clinical performance. The DL advantage is partly built in, since the label depends on the trend. *Defense*: this is stated everywhere (report, data.md, slide 7), the consequence is measured (oracle 0.636 versus 0.889), and the assignment allows us to "build" the dataset. *Never* present the GRU's 0.763 as a medical result.

2. **"Your thresholds are arbitrary (p ≥ 0.7, SpO2 < 92, cost weights)."** True. The clinical thresholds are inspired by NEWS2, but not validated. The confidence thresholds and the cost weights are design choices. *What we measured*: the sensitivity to priority weights (ratio 3 versus 10), and that of the L01/L02 threshold (`experiments/threshold_sensitivity.py`, report 10.4, slide 12). For τ from 0.5 to 0.9, the Critical recall of the ICU decision goes from 0.885 to 0.487 and the precision from 0.734 to 0.927. τ = 0.6 looks slightly better on the test set, but choosing τ on the test set would be leakage: we keep 0.7, fixed a priori. *What is still missing*: the sensitivity of the clinical thresholds (SpO2, BP).

3. **"The ML model's Critical recall (0.308) is unacceptable for a triage system."** On its own, yes. *Defense*: the ML model is never alone. The DL model (0.872), rule R13 and the KB complement it, and calibration is essential for the thresholds to be meaningful. We report the drop caused by calibration instead of hiding it.

4. **"A* is slower than UCS: your heuristic is useless."** In wall-clock time, at our sizes, that is correct. A* expands 31 % fewer states on average. We present this as a trade-off between the cost and the quality of the heuristic, not as a win. The experiments stop at 10 patients on random instances: we have not shown the crossover point.

5. **"The temporal model is simplistic."** An action lasts one step, there is no parallelism and no durations, and a resource serves a single patient. The consequence is visible in scenario 2 (P2 not served). This is deliberate, reported by the agent and listed in future work (PDDL 2.1, shared resources).

### Presentation weaknesses to watch

6. **Differences from the assignment's examples.**
   - The ML model predicts `Critical 0.89` for P1, not `High 0.87`.
   - The SpO2 in row t4 is 88 instead of 89 (to stay consistent with the description of P1).
   - `AssignDoctor` requires `Allocated(p,d)` rather than `PatientWaiting(p)`.

   These three differences are explained in the report. Announce them *before* someone finds them.

7. **Timing of the "ICU unavailable" event.** The assignment mentions a failure *before* the transfer. In our scenario 2, ICU1 fails just *after* P1's transfer (t=4). This is a harder case (the patient must leave the bed), but we must be able to explain it. The "before the transfer" scenario can be shown live through the form: take ICU1 out of service before executing `TransferToICU`.

8. **Team size.** The assignment says "Teams of 5 or 6 students". The team went down to 4 members. *Confirm in writing with the teacher before the defense.* The split was redone (`docs/team.md`, report ch. 12): each block has a single owner, and the workload is about 25 points per member.

9. **Git history.** The commits were made from a single account and grouped by block. If the jury examines individual contributions, the history does not show them. *Recommendation*: each member must be able to re-explain every line of their module. The defense questions are individual.

10. **Deadline.** The assignment says "Project Deadline: December 1st, 2026". The defense is scheduled for the week of December 7. *Check with the teacher*: the submission date for the report and repository may differ from the defense date.

### Strengths to highlight

- **Real integration**: the resolution proof of `RequiresICU(P1)` goes through `DL_Risk`, and `ReserveICUBed` requires the derived fact `CriticalRisk`. The test `test_without_learning_evidence_no_icu` shows that removing learning changes the decision.
- **Justified and parsimonious replanning** (scenario 3: 2 replannings for 5 measurements).
- **Experiments that changed the design**: the priority weights, feature selection by permutation, moving to 5 seeds for GRU versus LSTM.
- **Rigour**: 111 tests, including A* optimality against brute force, numerically checked admissibility, and agreement between resolution and forward chaining.

## 5. Corrections made while proofreading the report against the code

These claims from the first draft of the report were corrected after checking the code and results:

- state reduction by A*: "25 to 57 %" corrected to "31 % on average (9 to 57 %)";
- unification example replaced by the one the test actually checks (the assignment's example);
- description of the interface test aligned with `test_interface.py`;
- planner tie-breaking completed (deeper nodes first);
- scenario 2: "clinical" justification for the monitor choice removed. Both options have the same cost, and the tie-break is arbitrary.

## 6. Remaining risks before the defense

| Risk | Mitigation |
|---|---|
| Slow torch installation on the day | install the day before; plan B with the saved logs |
| Team of 4 instead of 5–6 | written confirmation from the teacher; split in `docs/team.md` |
| Question on a line of code not mastered | each member rereads their package with `questions_answers.md` |
| Running over time | timed rehearsal with `demo_script.md` (target: 23 min) |
| Report edited on Overleaf with unchecked numbers | rule: every number must come from `results/` |
