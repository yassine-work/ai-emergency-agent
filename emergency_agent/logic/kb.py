"""Knowledge Base: facts, Horn rules and forward-chaining deduction with traces.

Non-monotonic updates (a patient's vitals change, an ML prediction is
replaced) are handled by *recomputation*: base facts (perception, ML, DL) are
the only stored truth; derived facts are recomputed from scratch by
``infer()`` after every change. This avoids stale conclusions without a full
truth-maintenance system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Iterator

from emergency_agent.contracts import FactOrigin, FactRecord

from .builtins import evaluate, is_builtin
from .parser import parse_atom, parse_rule
from .terms import Atom, Const, Var, atom, term_vars
from .unify import Substitution, format_subst, subst_atom, unify


@dataclass(frozen=True)
class Rule:
    """A Horn rule ``body -> head`` with an identifier used in traces."""

    id: str
    body: tuple[Atom, ...]
    head: Atom
    description: str = ""

    @classmethod
    def parse(cls, rule_id: str, text: str, description: str = "") -> "Rule":
        """Build a rule from its textual form and check that it is range-restricted."""
        body, head = parse_rule(text)
        rule = cls(rule_id, tuple(body), head, description)
        rule.check_safe()
        return rule

    def check_safe(self) -> None:
        """Every head/built-in variable must appear in a regular body atom (finite, ground derivations)."""
        bound: set[Var] = set()
        for a in self.body:
            if not is_builtin(a):
                bound |= term_vars(a)
        unsafe = term_vars(self.head) - bound
        for a in self.body:
            if is_builtin(a):
                unsafe |= term_vars(a) - bound
        if unsafe:
            raise ValueError(f"rule {self.id} is not range-restricted: {sorted(map(str, unsafe))}")

    @property
    def regular_body(self) -> tuple[Atom, ...]:
        return tuple(a for a in self.body if not is_builtin(a))

    @property
    def builtin_body(self) -> tuple[Atom, ...]:
        return tuple(a for a in self.body if is_builtin(a))

    def __str__(self) -> str:
        return f"{' ∧ '.join(map(str, self.body))} → {self.head}"


@dataclass(frozen=True)
class Derivation:
    """How a fact was derived: rule, unifier and ground premises (one inference step)."""

    fact: Atom
    rule_id: str
    theta: str
    premises: tuple[Atom, ...]

    def __str__(self) -> str:
        return f"[{self.rule_id}] {' ∧ '.join(map(str, self.premises))} ⊢ {self.fact}   θ={self.theta}"


def record_to_atom(rec: FactRecord) -> Atom:
    """Convert an exchanged ``FactRecord`` into an internal atom."""
    return atom(rec.predicate, *rec.args)


def atom_to_record(a: Atom, origin: FactOrigin, rule_id: str | None = None) -> FactRecord:
    """Convert a ground atom into an exchanged ``FactRecord``."""
    args = []
    for t in a.args:
        if not isinstance(t, Const):
            raise ValueError(f"cannot export non-ground atom {a}")
        args.append(t.value)
    return FactRecord(predicate=a.predicate, args=tuple(args), origin=origin, rule_id=rule_id)


@dataclass
class KnowledgeBase:
    """Facts + rules + deduction."""

    rules: list[Rule] = field(default_factory=list)
    _base: dict[Atom, FactOrigin] = field(default_factory=dict)
    _derived: dict[Atom, Derivation] = field(default_factory=dict)

    # ------------------------------------------------------------------ facts
    def tell(self, fact: Atom | str, origin: FactOrigin = FactOrigin.PERCEPTION) -> None:
        """Add a ground base fact. Derived conclusions are refused (they must be inferred)."""
        a = parse_atom(fact) if isinstance(fact, str) else fact
        if not a.is_ground():
            raise ValueError(f"facts must be ground: {a}")
        if origin == FactOrigin.DERIVED:
            raise ValueError("derived facts are produced by infer(), not told")
        self._base[a] = origin

    def tell_records(self, records: Iterable[FactRecord]) -> None:
        """Add several exchanged facts (perception / ML / DL)."""
        for r in records:
            self.tell(record_to_atom(r), r.origin)

    def retract_where(self, *, origin: FactOrigin | None = None, predicate: str | None = None,
                      subject: str | None = None) -> int:
        """Remove base facts matching all given criteria; return how many were removed."""
        doomed = [a for a, o in self._base.items()
                  if (origin is None or o == origin)
                  and (predicate is None or a.predicate == predicate)
                  and (subject is None or (a.args and a.args[0] == Const(subject)))]
        for a in doomed:
            del self._base[a]
        return len(doomed)

    def base_facts(self) -> dict[Atom, FactOrigin]:
        """Copy of the stored (non-derived) facts and their origin."""
        return dict(self._base)

    def derived(self) -> dict[Atom, Derivation]:
        """Facts derived by the last ``infer()`` call."""
        return dict(self._derived)

    def all_facts(self) -> set[Atom]:
        """Base and derived facts."""
        return set(self._base) | set(self._derived)

    def holds(self, fact: Atom | str) -> bool:
        """Is the ground fact in the current closure?"""
        a = parse_atom(fact) if isinstance(fact, str) else fact
        return a in self._base or a in self._derived

    def query(self, pattern: Atom | str) -> list[Substitution]:
        """All substitutions making ``pattern`` match a fact of the closure (unification-based)."""
        p = parse_atom(pattern) if isinstance(pattern, str) else pattern
        out = []
        for f in sorted(self.all_facts(), key=str):
            theta = unify(p, f)
            if theta is not None:
                out.append({v: t for v, t in theta.items() if v in term_vars(p)})
        return out

    def to_records(self) -> list[FactRecord]:
        """Export the closure as ``FactRecord`` objects (base first, then derived)."""
        recs = [atom_to_record(a, o) for a, o in sorted(self._base.items(), key=lambda kv: str(kv[0]))]
        recs += [atom_to_record(a, FactOrigin.DERIVED, d.rule_id)
                 for a, d in sorted(self._derived.items(), key=lambda kv: str(kv[0]))]
        return recs

    # -------------------------------------------------------------- deduction
    def infer(self) -> list[Derivation]:
        """Recompute the deductive closure by semi-naive forward chaining.

        Returns the derivations in the order they were produced (inference trace).
        """
        self._derived = {}
        known: set[Atom] = set(self._base)
        index: dict[str, set[Atom]] = {}
        for a in known:
            index.setdefault(a.predicate, set()).add(a)
        delta: set[Atom] = set(known)
        trace: list[Derivation] = []
        while delta:
            new: dict[Atom, Derivation] = {}
            for rule in self.rules:
                for theta, premises in self._match(rule.regular_body, index, {}):
                    if not any(p in delta for p in premises):
                        continue  # semi-naive: only joins that use a fact new in the last round
                    if not all(evaluate(subst_atom(b, theta)) for b in rule.builtin_body):
                        continue
                    head = subst_atom(rule.head, theta)
                    if head in known or head in new:
                        continue
                    full = tuple(premises) + tuple(subst_atom(b, theta) for b in rule.builtin_body)
                    new[head] = Derivation(head, rule.id, format_subst(theta), full)
            for head, d in new.items():
                known.add(head)
                index.setdefault(head.predicate, set()).add(head)
                self._derived[head] = d
                trace.append(d)
            delta = set(new)
        return trace

    def _match(self, body: tuple[Atom, ...], index: dict[str, set[Atom]],
               theta: Substitution) -> Iterator[tuple[Substitution, list[Atom]]]:
        """Enumerate substitutions satisfying a conjunction of regular atoms."""
        if not body:
            yield theta, []
            return
        first, rest = body[0], body[1:]
        pattern = subst_atom(first, theta)
        for fact in sorted(index.get(first.predicate, ()), key=str):
            theta2 = unify(pattern, fact, theta)
            if theta2 is None:
                continue
            for theta3, prem in self._match(rest, index, theta2):
                yield theta3, [fact, *prem]

    # ------------------------------------------------------------ explanation
    def explain(self, fact: Atom | str, indent: int = 0) -> list[str]:
        """Proof tree of a fact in the closure (derived facts are expanded recursively)."""
        a = parse_atom(fact) if isinstance(fact, str) else fact
        pad = "  " * indent
        if a in self._base:
            return [f"{pad}{a}   [fait {self._base[a].value}]"]
        if a in self._derived:
            d = self._derived[a]
            lines = [f"{pad}{a}   [règle {d.rule_id}, θ={d.theta}]"]
            for p in d.premises:
                if is_builtin(p):
                    lines.append(f"{pad}  {p}   [prédicat intégré : vrai]")
                else:
                    lines += self.explain(p, indent + 1)
            return lines
        return [f"{pad}{a}   [non déductible]"]

    def rule(self, rule_id: str) -> Rule:
        """Rule by identifier."""
        for r in self.rules:
            if r.id == rule_id:
                return r
        raise KeyError(rule_id)

