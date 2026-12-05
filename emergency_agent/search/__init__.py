"""Block 4 - Resource allocation as state-space search (Uniform Cost Search, A*, greedy reference).

Owner: E4.
"""

from .algorithms import solve
from .problem import AllocationProblem, Option

__all__ = ["AllocationProblem", "Option", "solve"]
