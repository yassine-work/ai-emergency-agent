"""Machine Learning risk prediction on structured patient features -> ML_Risk facts.

Train with ``python -m emergency_agent.learning.ml.train``.
"""

from .predictor import MLRiskPredictor

__all__ = ["MLRiskPredictor"]
