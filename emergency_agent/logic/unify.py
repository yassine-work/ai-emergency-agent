"""Robinson unification with occurs-check, substitutions and renaming (from scratch)."""

from __future__ import annotations

import itertools
from typing import Mapping

from .terms import Atom, Const, Fn, Literal, Term, Var, term_vars

Substitution = dict[Var, Term]

_fresh_counter = itertools.count(1)


def walk(t: Term, theta: Mapping[Var, Term]) -> Term:
    """Follow variable bindings until reaching a non-bound term."""
    while isinstance(t, Var) and t in theta:
        t = theta[t]
    return t


def substitute(x: Term, theta: Mapping[Var, Term]) -> Term:
    """Apply a substitution to a term (fully, recursively)."""
    x = walk(x, theta)
    if isinstance(x, Fn):
        return Fn(x.functor, tuple(substitute(a, theta) for a in x.args))
    return x


def subst_atom(a: Atom, theta: Mapping[Var, Term]) -> Atom:
    """Apply a substitution to an atom."""
    return Atom(a.predicate, tuple(substitute(t, theta) for t in a.args))


def subst_literal(lit: Literal, theta: Mapping[Var, Term]) -> Literal:
    """Apply a substitution to a literal."""
    return Literal(subst_atom(lit.atom, theta), lit.positive)


def occurs(v: Var, t: Term, theta: Mapping[Var, Term]) -> bool:
    """Occurs-check: does variable ``v`` occur in ``t`` (under ``theta``)?"""
    t = walk(t, theta)
    if t == v:
        return True
    if isinstance(t, Fn):
        return any(occurs(v, a, theta) for a in t.args)
    return False


def unify_terms(a: Term, b: Term, theta: Substitution | None = None) -> Substitution | None:
    """Most general unifier of two terms extending ``theta``, or ``None`` if they do not unify.

    Numbers are compared by value, so ``Const(39)`` unifies with ``Const(39.0)``.
    """
    theta = dict(theta or {})
    stack: list[tuple[Term, Term]] = [(a, b)]
    while stack:
        s, t = stack.pop()
        s, t = walk(s, theta), walk(t, theta)
        if s == t:
            continue
        if isinstance(s, Var):
            if occurs(s, t, theta):
                return None
            theta[s] = t
        elif isinstance(t, Var):
            if occurs(t, s, theta):
                return None
            theta[t] = s
        elif isinstance(s, Const) and isinstance(t, Const):
            if not (_is_num(s.value) and _is_num(t.value) and s.value == t.value):
                return None
        elif isinstance(s, Fn) and isinstance(t, Fn):
            if s.functor != t.functor or len(s.args) != len(t.args):
                return None
            stack.extend(zip(s.args, t.args))
        else:
            return None
    return theta


def unify(a: Atom, b: Atom, theta: Substitution | None = None) -> Substitution | None:
    """Most general unifier of two atoms (same predicate and arity required)."""
    if a.predicate != b.predicate or len(a.args) != len(b.args):
        return None
    return unify_terms(Fn("_", a.args), Fn("_", b.args), theta)


def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def resolve_bindings(theta: Mapping[Var, Term], variables: set[Var] | None = None) -> Substitution:
    """Fully dereferenced substitution restricted to ``variables`` (for display/answers)."""
    keys = variables if variables is not None else set(theta)
    return {v: substitute(v, theta) for v in keys if v in theta}


def format_subst(theta: Mapping[Var, Term]) -> str:
    """Readable form ``{x/P1, p/0.91}`` (sorted for determinism)."""
    items = sorted((str(k), str(substitute(v, theta))) for k, v in theta.items())
    return "{" + ", ".join(f"{k}/{v}" for k, v in items) + "}"


def _renaming(vs: set[Var]) -> Substitution:
    """Map every variable to a fresh one: ``x`` -> ``x__7`` (previous suffixes are dropped)."""
    suffix = f"__{next(_fresh_counter)}"
    return {v: Var(v.name.split("__")[0] + suffix) for v in vs}


def rename_literals(lits: frozenset[Literal]) -> frozenset[Literal]:
    """Standardise a clause apart (fresh variable names)."""
    vs: set[Var] = set()
    for lit in lits:
        vs |= term_vars(lit)
    theta = _renaming(vs)
    return frozenset(subst_literal(l, theta) for l in lits)


def rename_atoms(atoms: list[Atom]) -> list[Atom]:
    """Standardise a rule (list of atoms) apart (fresh variable names)."""
    vs: set[Var] = set()
    for a in atoms:
        vs |= term_vars(a)
    theta = _renaming(vs)
    return [subst_atom(a, theta) for a in atoms]
