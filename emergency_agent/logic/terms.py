"""First-order terms, atoms and literals (implemented from scratch).

Conventions (as in the project statement): identifiers starting with a
lowercase letter are *variables* (``x``, ``p``), identifiers starting with an
uppercase letter and numbers are *constants* (``P1``, ``ChestPain``, ``0.91``).
Function symbols (``Fn``) are supported by unification for generality; the
domain rules themselves are function-free (Datalog-like Horn clauses).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union

Value = Union[str, int, float]


@dataclass(frozen=True, slots=True)
class Var:
    """A logical variable."""

    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True, slots=True)
class Const:
    """A constant symbol or a number."""

    value: Value

    def __str__(self) -> str:
        return str(self.value)


@dataclass(frozen=True, slots=True)
class Fn:
    """A compound term ``f(t1, ..., tn)``."""

    functor: str
    args: tuple["Term", ...]

    def __str__(self) -> str:
        return f"{self.functor}({','.join(map(str, self.args))})"


Term = Union[Var, Const, Fn]


@dataclass(frozen=True, slots=True)
class Atom:
    """An atomic formula ``P(t1, ..., tn)``."""

    predicate: str
    args: tuple[Term, ...] = ()

    def __str__(self) -> str:
        return f"{self.predicate}({','.join(map(str, self.args))})"

    def is_ground(self) -> bool:
        """True if the atom contains no variable."""
        return not term_vars(self)


@dataclass(frozen=True, slots=True)
class Literal:
    """An atom or its negation (used by resolution)."""

    atom: Atom
    positive: bool = True

    def negate(self) -> "Literal":
        """Complementary literal."""
        return Literal(self.atom, not self.positive)

    def __str__(self) -> str:
        return str(self.atom) if self.positive else f"¬{self.atom}"


def term_vars(x: Term | Atom | Literal) -> set[Var]:
    """Set of variables occurring in a term, atom or literal."""
    if isinstance(x, Var):
        return {x}
    if isinstance(x, Const):
        return set()
    if isinstance(x, Literal):
        return term_vars(x.atom)
    out: set[Var] = set()
    for a in x.args:
        out |= term_vars(a)
    return out


def const(value: Value) -> Const:
    """Build a constant, normalising integral floats (``39.0`` -> ``39``)."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return Const(value)


def atom(predicate: str, *args: Term | Value) -> Atom:
    """Convenience constructor: plain Python values become constants."""
    return Atom(predicate, tuple(a if isinstance(a, (Var, Const, Fn)) else const(a) for a in args))
