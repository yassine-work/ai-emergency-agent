"""Deep Learning (GRU) risk prediction on vital-sign sequences -> DL_Risk facts.

Owner: E3. Train with ``python -m emergency_agent.learning.dl.train``.
"""

from .predictor import DLRiskPredictor

__all__ = ["DLRiskPredictor"]
