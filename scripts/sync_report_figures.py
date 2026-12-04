"""Copy experiment figures into the LaTeX project (docs/report/figures) so it compiles on Overleaf.

Run:  python scripts/sync_report_figures.py
"""

from __future__ import annotations

import shutil

from emergency_agent.config import RESULTS_DIR, ROOT_DIR

FIGURES = ["ml/ml_confusion.png", "ml/ml_reliability.png", "dl/dl_confusion.png", "dl/dl_reliability.png",
           "dl/dl_learning_curve.png", "search/search_scaling.png"]


def main() -> None:
    """Copy every figure listed in FIGURES."""
    dest = ROOT_DIR / "docs" / "report" / "figures"
    dest.mkdir(parents=True, exist_ok=True)
    for rel in FIGURES:
        shutil.copy2(RESULTS_DIR / rel, dest / rel.split("/")[-1])
        print(f"copied {rel}")


if __name__ == "__main__":
    main()
