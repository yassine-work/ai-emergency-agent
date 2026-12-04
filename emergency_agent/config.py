"""Project-wide configuration: paths and the global random seed."""

from __future__ import annotations

import os
import random
from pathlib import Path

import numpy as np

SEED: int = 42

ROOT_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = ROOT_DIR / "data"
GENERATED_DATA_DIR: Path = DATA_DIR / "generated"
MODELS_DIR: Path = ROOT_DIR / "models"
RESULTS_DIR: Path = ROOT_DIR / "results"
SCENARIOS_DIR: Path = ROOT_DIR / "scenarios"


def set_global_seed(seed: int = SEED) -> None:
    """Seed every random number generator used in the project.

    PyTorch is seeded only if it is installed, so that modules which do not
    need deep learning can be imported without it.
    """
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch

        torch.manual_seed(seed)
        torch.use_deterministic_algorithms(True, warn_only=True)
    except ImportError:  # pragma: no cover - torch is a declared dependency
        pass
