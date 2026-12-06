# Likely jury questions and answers (at least 10 per member)

> All numbers come from `results/` (seed 42) and from the report. Never quote a number that is not there.
> When in doubt, answer "let me check in the code", open the file and show it.
> Team of 4: detailed split in `docs/team.md`.

---

## E1 (Oussama LEJMI): environment (Block 1), orchestrator (Block 6), interface, demonstration

**1. Why is availability not a stored attribute?**
It is *derived*: `is_available(r) = r.operational ∧ r not assigned`. Storing it would create two sources of truth that can diverge, for example a failed resource still marked available. The invariants of `HospitalState` (a resource assigned at most once, no assignment of an out-of-service resource) are checked at construction.

**2. How do you handle non-monotonicity (a resource fails)?**
Perception facts are *regenerated* at every cycle from the state. The ML/DL facts of the affected patients are retracted (`retract_where`), then the closure is recomputed by forward chaining. We do not do belief revision: we recompute. This is correct and fast enough at our scale (a few dozen facts).

**3. When does the agent replan?**
In three cases only: (i) the derived requirements have changed, (ii) a resource has changed state, (iii) the validator rejects the remaining plan. Otherwise it continues its plan and records that in the log. In scenario 3, over 5 measurements, it replans twice and continues three times.

**4. What if a precondition becomes false between two cycles?**
`step()` checks each action's preconditions against the real state before executing it. An invalid action is never executed: the agent records it in the log and starts a new deliberation. The test `test_execution_monitoring_blocks_invalid_action` triggers this case.

**5. Why pure transition functions?**
`apply_event`, `assign` and `release` return a new state. Tests are deterministic, the planner can simulate actions without side effects, and we can compare before and after (the `ChangeSet` lists the affected patients and resources).

**6. How does the interface meet "convert the input into an internal representation"?**
Each Streamlit form builds a contract object (`PatientArrival`, `ResourceStatusChange`, `VitalsUpdate`) validated by pydantic. Invalid input is rejected with the error message. The object is passed to `agent.perceive()`, then converted into facts by `state_to_facts`. The interface test takes ICU1 out of service through the form and checks that the replanning is displayed.

**7. Why priority weights of 1 / 10 / 100 / 1000?**
So that a critical requirement dominates any combination of less severe requirements. With a ratio of 3 (ablation), the optimum left on average 0.4 critical requirements unserved for 8 patients. That goes against the objective of the assignment.

**8. Why does P2 get no physician in scenario 2?**
Two physicians, two critical patients, and our model requires a resource to serve only one patient at a time. Lexicographic priority serves the critical patients first. The agent *reports* this as a violation instead of hiding it. Modelling shared resources is listed as future work.

**9. What is the main limitation of your environment model?**
Discrete time (one action is one step), no care duration, no location. This choice keeps the state space tractable for exact methods (UCS, A*, STRIPS).

**10. What does a `DecisionTrace` contain?**
The time, the trigger, the predictions, the base facts by origin, the derived facts with rule and θ, the resolution proofs of the ICU requirements, the requirements, the allocation (statistics, violations) and the plan. It is the basis of the log and of explainability.

**11. What if the demonstration crashes?**
A three-level plan B: the CLI live (2 to 3 s per scenario), then the saved logs in `results/scenarios/`, then slides 14 to 16 with the real numbers.

---

## E2 (Wissem MEKKI): logic (Block 2), planning (Block 5), scenarios, tests

**1. Explain unification and the occurs check.**
Robinson: we walk both terms while applying the current substitution, and bind a variable to the opposite term if it does not occur in it. Without the occurs check, `x` and `f(x)` would be unified into an infinite term, which is unsound. The assignment's example: `RequiresSpecialist(x,Cardiology)` and `RequiresSpecialist(P1,Cardiology)` give `{x/P1}`.

**2. Is resolution complete?**
It is sound. For consistent Horn clauses, resolution with *set-of-support*, where the support is the negated query, is refutation-complete. Since first-order logic is only semi-decidable in general, we impose a limit of 2000 steps: reaching it gives "unknown", never "false". An exhausted space gives "not entailed".

**3. Why both forward chaining and resolution?**
Forward chaining computes the *whole* closure once per cycle: that is efficient for extracting the requirements. Resolution justifies a *specific* conclusion (`RequiresICU(P1)?`) with a formal proof. A test checks that the two agree.

**4. How do you handle numeric comparisons (SpO2 < 92)?**
With built-in predicates evaluated by procedural attachment as soon as their arguments are ground. In resolution, a true literal `¬GreaterEq(0.99,0.7)` is deleted; a clause containing an already-true literal is discarded.

**5. Why check rule safety?**
Every variable in the head must appear in the body (*range-restricted*). Forward chaining then only produces ground facts. With no functions in heads, the closure is finite and the computation terminates.

**6. What does "semi-naive" mean?**
At each iteration, a rule fires only if at least one premise unifies with a fact that is *new* since the previous iteration. The same derivations are not redone.

**7. How do ML and DL enter the logic?**
As facts `ML_Risk(P,class,p)` and `DL_Risk(P,class,p)`, used by threshold rules (L01 to L07). For example `DL_Risk(x,Critical,p) ∧ GreaterEq(p,0.7) → CriticalRisk(x)`. An uncertain prediction (p < threshold) triggers nothing. A test checks that without learning evidence, the ICU is not allocated.

**8. Why a dominance policy in requirement extraction?**
To avoid inconsistent duplicate needs: ICU dominates the emergency bed, the monitor is dropped if ICU is required, the examination room is used only if no bed is required, and `RequiresSpecialist` refines `RequiresDoctor`.

**9. Why Horn logic and not full first-order logic?**
Inference is efficient, the closure is finite, and the expressiveness is enough for "if… then…" rules. The price: no disjunction in the head, no negation as failure. `NotUrgent` is computed on the planning side from the absence of `RequiresUrgentEvaluation`.

**10. How did you test?**
111 pytest tests: contracts, environment, unification (edge cases), forward chaining, resolution (proof, non-entailment, answer extraction), ML, DL, search (optimality, brute force, admissibility), planning, agent (3 end-to-end scenarios) and interface (Streamlit `AppTest`).

**11. Difference between search and planning?**
Search chooses *which configuration* (cost optimisation, no order). Planning finds *which order of actions* reaches it while respecting preconditions. Merging them would multiply the spaces (order × assignments).

**12. Is your planner optimal?**
A* with h = ⌈remaining goals / M⌉, where M is the maximum number of goals added by one action. h is admissible, so the plan has minimal length. At equal f, we prefer deeper nodes, then releases, then high-priority patients.

**13. How do you guarantee that no action has a false precondition?**
The planner only applies applicable actions. An independent validator replays every plan. During execution, the agent re-checks each action against the real state. A test checks that real execution produces exactly the STRIPS effects.

**14. Why does `ReserveICUBed` require `CriticalRisk(p)`?**
It is the assignment's example. `CriticalRisk` is a fact derived by the KB and injected into the planner's initial state: it is impossible to reserve the ICU without a logical justification. A test checks this.

---

## E3 (Raef FAHEM): all of Block 3: simulated data, ML and DL

**1. Why simulated data?**
No public dataset provides snapshots, time series of the same patients and 4 risk classes all at once. MIMIC and eICU require credentialing. The generator is reproducible (seed 42) and documented (`docs/data.md`). Its main limitation is circularity, and we state it.

**2. How is the label defined?**
`s_T + 3·max(drift,0) + 0.08·[age ≥ 65]`, cut at the thresholds 0.32 / 0.55 / 0.74. It is a projected severity. We add 4 % noise towards a neighbouring class.

**3. Why the random forest?**
Best cross-validated macro F1 (0.524 ± 0.014), the criterion fixed before looking at the test set. The test gives 0.544 before calibration and 0.560 after. It captures non-linear interactions (for example low BP and chest pain) without normalisation.

**4. Logistic regression has a better Critical recall (0.615): why not choose it?**
It predicts Critical much more often, at the cost of an accuracy of 0.587 versus 0.675. In our architecture, critical recall is also ensured by the DL model (0.872) and the rules (R13). The ML model is not the only safeguard.

**5. Your F1 of 0.56 is low. Why?**
Oracle diagnosis on the hidden variables: without the trend, the ceiling is 0.636. The rest of the risk is invisible in a snapshot. On deteriorating patients, the ML model only reaches 0.344. This justifies the DL model.

**6. How did you select the features?**
Mutual information of each feature, compared with the maximum obtained over 30 permutations of the label. The 2 noise variables are discarded (arrival_hour 0.0044 below a threshold of 0.0191; weight_kg 0), along with 3 uninformative symptoms. 13 features are kept.

**7. Why calibrate, if it lowers Critical recall (0.359 → 0.308)?**
The KB compares the probability with thresholds (p ≥ 0.7). Without calibration, those thresholds are meaningless. The ECE goes from 0.080 to 0.026, and the log-loss and Brier score improve. The trade-off is deliberate and reported.

**8. Overfitting?**
Hyperparameters chosen by stratified 5-fold cross-validation, test set used only once. The CV/test gap is small (0.524 versus 0.544), and the forest depth is bounded.

**9. How do you handle the imbalance (6.5 % Critical)?**
Class weighting, macro F1 as the criterion, Critical recall tracked separately. Without weighting, Critical recall falls to 0.244.

**10. Your prediction for P1 differs from the assignment (High 0.87). Why?**
The assignment gives an illustrative example. Our model actually predicts `ML_Risk(P1,Critical,0.89)`, and we report the real value. The assignment's rule based on `ML_Risk(…,High,…)` (L07) does fire in scenario 3, at t1 (High 0.52).

**11. Why a recurrent network and not a CNN or a Transformer?**
The sequences are short (3 to 8 measurements) and of variable length, and the drift is slow and cumulative. An RNN accumulates a state. A 1D CNN looks for local patterns. A Transformer is oversized for 8 steps and 4,800 sequences, with a high risk of overfitting.

**12. GRU or LSTM?**
Over 5 seeds: GRU 0.765 ± 0.003 versus LSTM 0.755 ± 0.012. The GRU is slightly better, 4 times more stable, with 20 % fewer parameters (5,028 versus 6,308). With seed 42 alone, the LSTM looked better: that is why we ran 5 seeds. The gap is small; the choice rests on stability.

**13. How do you handle variable lengths?**
`pack_padded_sequence`: padding does not influence the hidden state. During training, random truncation between 3 and 8 measurements (augmentation). With 4 measurements, F1 0.734.

**14. How do you avoid overfitting?**
Small model (32 units), dropout 0.2, early stopping on validation macro F1 (patience 12), restoring the best epoch (18, stopped at 30). Learning curves are in the report.

**15. What does the DL model really add over the ML model?**
Macro F1 0.763 versus 0.560; Critical recall 0.872 versus 0.308; on deteriorating patients, 0.706 versus 0.344. In scenario 3, the DL model triggers ICU at t2, the ML model only at t3.

**16. Isn't that gain built in by the generator?**
Partly, yes: the label depends on the trend. This is a deliberate choice (the principle of continuous monitoring) and it is stated in the limitations. The "trend features + logistic regression" baseline (0.633) shows what a hand-computed trend brings. The GRU goes beyond it.

**17. What is temperature scaling?**
We divide the logits by T, fitted on the validation set (T = 0.9). The argmax does not change (same F1), but the probabilities are better calibrated: ECE 0.032 → 0.019.

**18. What happens for a patient who has just arrived?**
Below 2 measurements, `DLRiskPredictor` abstains: only the ML model provides evidence. This is an explicit complementarity.

**19. Why weighted cross-entropy?**
The classes are imbalanced: a weight inversely proportional to frequency prevents the network from ignoring Critical.

---

## E4 (Yassine TRABELSI): search (Block 4), experiments, slides

**1. Formulate your search problem.**
State (k, U): k patients decided, U resources committed. Initial (0, ∅); goal k = n. Action: an option for patient k (compatible resource, degraded substitute or unserved). Transition U ∪ resources. Cost: the terms weighted by priority.

**2. Prove that your heuristic is admissible.**
h(k,U) = the sum, over each remaining patient, of the minimum cost of their options on the free resources. Any real completion pays at least this minimum for each patient, because it must also respect conflicts. h relaxes the conflicts, so it never overestimates. Consistency: U grows along a path, so the options shrink and the minima increase; hence h(n) ≤ c(n,n') + h(n').

**3. A* is slower than UCS: what is it for?**
A* expands on average 31 % fewer states, but computing h requires enumerating the options of every remaining patient at each node. It is the trade-off between the cost and the quality of the heuristic. On larger or more constrained instances, the reduction in nodes eventually wins. Static A* (in O(1)) shows the other extreme: poorly informed, it expands almost no fewer states.

**4. Why isn't greedy enough?**
With lexicographic weights, it is optimal on our instances. With a ratio of 3, it is suboptimal on 10 to 40 % of instances. A* guarantees the optimum whatever the weights.

**5. Why is critical coverage not a hard constraint?**
With two critical patients and one ICU bed, the problem would become unsolvable. Coverage is handled through the cost, and shortfalls are reported as violations.

**6. What is symmetry breaking, and does it preserve optimality?**
Among interchangeable resources, only the first free member is offered. Optimality is preserved because they have the same cost. Exception: a held resource forms its own class, otherwise we could not prefer continuity of care.

**7. Why the 0.7 threshold in L01/L02?**
It was fixed a priori, then its sensitivity was measured on the 1,200 test patients (`experiments/threshold_sensitivity.py`). At τ = 0.7, the ICU decision has a Critical recall of 0.808 and a precision of 0.851. At 0.5: 0.885 and 0.734. At 0.9: 0.487 and 0.927. The rules alone detect only 4 patients: fusion is essential. Choosing τ on the test set would be information leakage; it should be tuned on the validation set or set by an expert.

**8. How did you evaluate your search algorithms?**
On random instances (`random_instance`, scarcity 0.7) of 3 to 10 patients, with 10 seeds per size, i.e. 80 instances. We measure expanded and generated states, time, cost, coverage of critical requirements and the greedy gap to the optimum. UCS and A* find the same cost on 80/80 instances.

**9. What is static A* for?**
It is the other end of the trade-off: h precomputed once (minima with all resources free), O(1) lookup. It is admissible but poorly informed: it expands almost no fewer states than UCS. Together with the dynamic version, it shows that the quality of h matters as much as its cost.

**10. How would you scale to a whole hospital?**
The state space grows exponentially. Beyond a few dozen patients: integer linear programming for allocation, or weighted A* (f = g + w·h) with a suboptimality bound of w. Our experiments deliberately stop at 10 patients (a few tens of milliseconds at most).
