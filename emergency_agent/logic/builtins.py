"""Built-in comparison predicates (procedural attachment).

A rule such as ``OxygenSaturation(x,v) & Less(v,92) -> Hypoxemia(x)`` keeps the
numeric threshold *inside the logic* instead of pre-computing a symbolic fact.
A built-in atom is evaluated only once all its arguments are bound numbers.
"""

from __future__ import annotations

import operator
from typing import Callable

from .terms import Atom, Const

_OPS: dict[str, Callable[[float, float], bool]] = {
    "Less": operator.lt,
    "LessEq": operator.le,
    "Greater": operator.gt,
    "GreaterEq": operator.ge,
    "NotEqual": operator.ne,
}

BUILTIN_PREDICATES: frozenset[str] = frozenset(_OPS)


def is_builtin(a: Atom) -> bool:
    """True if the atom uses a built-in predicate."""
    return a.predicate in BUILTIN_PREDICATES


def evaluate(a: Atom) -> bool | None:
    """Truth value of a ground built-in atom, or ``None`` if it cannot be evaluated yet."""
    if len(a.args) != 2 or not all(isinstance(t, Const) for t in a.args):
        return None
    x, y = (t.value for t in a.args)  # type: ignore[union-attr]
    if a.predicate == "NotEqual":
        return x != y
    if not all(isinstance(v, (int, float)) for v in (x, y)):
        return None
    return _OPS[a.predicate](x, y)
