"""Generate the simulated cohort (tabular + sequences) and the shared train/test split.

Run:  python scripts/generate_data.py
"""

from __future__ import annotations

from emergency_agent.config import GENERATED_DATA_DIR, SEED, set_global_seed
from emergency_agent.learning.data import generate_cohort, save_cohort, split_indices


def main(n: int = 6000) -> None:
    """Generate, save and summarise the cohort."""
    set_global_seed(SEED)
    cohort = generate_cohort(n=n, seed=SEED)
    save_cohort(cohort, GENERATED_DATA_DIR)
    train, test = split_indices(cohort.labels)
    dist = cohort.tabular["risk"].value_counts(normalize=True).round(3).to_dict()
    print(f"{n} simulated patients (seed={SEED}) -> {GENERATED_DATA_DIR}")
    print(f"class distribution: {dist}")
    print(f"train={len(train)} test={len(test)}")


if __name__ == "__main__":
    main()
