# Data sheet — owner: E3

> **The data are entirely simulated.** No real patient data is used.
> Educational decision-support simulation: no real medical diagnosis or treatment.

## Why synthetic data

No public dataset provides all of the following at once:
1. tabular snapshots (age, vital signs, symptoms);
2. time series of the same patients;
3. a 4-class risk label (Low / Medium / High / Critical).

Yet that is what the ML/DL comparison in the assignment requires. Real clinical datasets (MIMIC,
eICU) also require credentialing and training, which does not fit the schedule. We therefore wrote a
reproducible generator: `emergency_agent/learning/data/generator.py`.

## Generation

```bash
python scripts/generate_data.py      # 6,000 patients, seed 42 -> data/generated/
```

| Item | Value |
|---|---|
| Patients | 6,000 (seed 42, NumPy PCG64 generator) |
| Split | 80 % train / 20 % test, stratified, **identical for ML and DL** (4,800 / 1,200) |
| Classes | Low 52.5 % · Medium 29.2 % · High 11.8 % · Critical 6.5 % (deliberate imbalance) |
| Sequences | 8 measurements × 5 vital signs (HR, systolic BP, SpO2, temperature, RR) |
| Tabular | age, 5 vital signs (latest measurement), 10 binary symptoms, 2 uninformative variables |

## Latent model (hidden variables, never given to the models)

- `condition` ∈ {cardiac, respiratory, infectious, abdominal, minor}: decides **which** vital signs
  deviate from normal and **which** symptoms are likely.
- Severity `s_t = s0 + drift · t` (with a little noise), clipped to [0, 1]. Each patient is
  *improving* (20 %), *stable* (55 %) or *deteriorating* (25 %).
- Vital signs = baseline value + condition-specific deviation × `s_t` + age effect + individual
  profile + measurement noise.

**Label**: `score = s_T + 3 · max(drift, 0) + 0.08 · [age ≥ 65]`, cut at the thresholds 0.32 / 0.55 / 0.74.
This is the **short-term projected** severity: a deteriorating patient is at higher risk than a
stable patient with the same vital signs. 4 % of the labels are then moved to a neighbouring class
(annotation noise).

## Deliberately introduced imperfections

| Imperfection | Role in the project |
|---|---|
| 3 % missing values (tabular vital signs) | justifies median imputation (preprocessing) |
| `arrival_hour`, `weight_kg` unrelated to the label | checks that feature selection discards them (it does) |
| Measurement noise, individual profile, spurious symptoms (3 %) | avoids a trivial problem |
| Label noise (4 %) | realistic ceiling: no model can reach 100 % |
| Class imbalance | justifies `class_weight`, macro F1 and Critical-class recall |

## What the data make it possible to measure (real results)

The "oracle" analysis in `results/ml/ml_report.json` is a diagnosis that uses the hidden variables
and is never deployed. With the final severity, the trend and the age, the maximum macro F1 is
**0.889**. Without the trend, it drops to **0.636**. A large part of the risk is therefore invisible
in a single snapshot: this is the measured justification for ML/DL complementarity (snapshot versus
sequence).

## Limitations (to be covered in the report)

1. **Circularity**: the models learn the generator's rules. Performance measures the ability to
   recover a known structure, **not** clinical performance.
2. **Invented thresholds and weights**: they are plausible, inspired by early-warning scores (NEWS2,
   qSOFA), but not clinically validated.
3. **DL advantage by construction**: the label depends on the trend. This is a deliberate choice
   (the principle of continuous monitoring), and it must be presented as such.
4. **No population drift**: train and test come from the same distribution, so performance would be
   lower on real data.
5. **Independent patients** and no treatments that would change the trajectory.
