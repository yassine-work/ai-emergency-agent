"""Resolution refutation with a readable step-by-step trace (implemented from scratch).

Procedure for a query ``Q``:

1. Clausal form of the KB: a fact is a positive unit clause; a rule
   ``B1 ∧ ... ∧ Bn → H`` becomes ``¬B1 ∨ ... ∨ ¬Bn ∨ H``.
   Only clauses whose predicates are *relevant* to ``Q`` (reachable backwards
   through the rules) are kept, which keeps traces readable.
2. The negated query ``¬Q`` is added. If ``Q`` has variables, an answer literal
   ``Answer(vars)`` is attached (Green's answer extraction).
3. Binary resolution with the **set-of-support** strategy (every resolvent
   descends from the negated query) and **unit preference** (shortest clause
   first). Variables are standardised apart before each resolution step.
4. Ground built-in literals are evaluated (procedural attachment): a true
   ``¬Less(88,92)`` literal is removed, a clause containing a false one is
   discarded because it is already satisfied.
5. Deriving the empty clause (or a clause made only of answer literals) proves
   that ``KB ⊨ Q``. The proof is reconstructed from the parent links.

Completeness: for a consistent set of Horn clauses (our KB) linear input
resolution with set of support is refutation-complete. A step limit keeps
the procedure terminating on any input; hitting it is reported as
"unknown", not as "false".
"""

from __future__ import annotations

import heapq
import itertools
import re
from dataclasses import dataclass, field

from .builtins import evaluate, is_builtin
from .kb import Rule
from .parser import parse_atom
from .terms import Atom, Literal, Term, Var, term_vars
from .unify import Substitution, rename_literals, subst_literal, substitute, unify

ANSWER = "Answer"


@dataclass(frozen=True)
class Clause:
    """A clause with provenance information for the trace."""

    id: int
    literals: frozenset[Literal]
    source: str  # "fact", "rule R12", "negated goal", "resolvent"
    parents: tuple[int, int] | None = None
    resolved_on: str | None = None
    theta: str | None = None
    notes: tuple[str, ...] = ()

    def is_empty(self) -> bool:
        return not self.literals

    def is_answer_only(self) -> bool:
        return bool(self.literals) and all(l.atom.predicate == ANSWER for l in self.literals)

    def text(self) -> str:
        if not self.literals:
            return "□"
        return " ∨ ".join(sorted((_pretty(str(l)) for l in self.literals), key=lambda s: (s.lstrip("¬"), s)))


@dataclass
class ResolutionResult:
    """Outcome of a refutation attempt."""

    query: str
    proved: bool
    exhausted: bool
    answers: list[dict[str, str]] = field(default_factory=list)
    initial_clauses: list[Clause] = field(default_factory=list)
    proof: list[Clause] = field(default_factory=list)
    resolvents_generated: int = 0
    steps: int = 0

    @property
    def status(self) -> str:
        """``proved`` / ``not entailed`` (search space exhausted) / ``unknown`` (step limit)."""
        if self.proved:
            return "proved"
        return "not entailed" if self.exhausted else "unknown"

    def trace(self) -> list[str]:
        """Human-readable resolution trace."""
        lines = [f"Requête : {self.query}", "Clauses de la KB (pertinentes) :"]
        used = {p for c in self.proof if c.parents for p in c.parents}
        for c in self.initial_clauses:
            mark = "*" if c.id in used else " "
            lines.append(f" {mark} C{c.id:<3} {c.text():<60} [{c.source}]")
        lines.append("Preuve par réfutation (set-of-support, préférence unitaire) :")
        if not self.proved:
            lines.append(f"  Aucune réfutation trouvée : {self.status} "
                         f"({self.steps} clauses traitées, {self.resolvents_generated} résolvantes).")
            return lines
        by_id = {c.id: c for c in self.initial_clauses + self.proof}
        k = 0
        for c in self.proof:
            if c.parents is None:
                continue
            k += 1
            a, b = (by_id[p] for p in c.parents)
            lines.append(f"  {k:>2}. C{a.id} [{a.text()}]  +  C{b.id} [{b.text()}]")
            lines.append(f"      sur {c.resolved_on}, θ = {c.theta}")
            for n in c.notes:
                lines.append(f"      {n}")
            lines.append(f"      ⇒ C{c.id} : {c.text()}")
        if self.answers:
            lines.append(f"Réponses : {', '.join(_fmt_answer(a) for a in self.answers)}")
        lines.append(f"Conclusion : la KB implique {self.query} "
                     f"({self.steps} clauses traitées, {self.resolvents_generated} résolvantes générées).")
        return lines


def _fmt_answer(a: dict[str, str]) -> str:
    return "{" + ", ".join(f"{k}/{v}" for k, v in sorted(a.items())) + "}"


def _pretty(s: str) -> str:
    """Hide renaming suffixes (x__12 -> x) in displayed clauses."""
    return re.sub(r"__\d+", "", s)


def _canonical(lits: frozenset[Literal]) -> tuple[str, ...]:
    """Variant-insensitive key used to discard duplicate clauses."""
    ordered = sorted(lits, key=lambda l: re.sub(r"\b[a-z]\w*", "?", str(l)))
    names: dict[str, str] = {}
    out = []
    for l in ordered:
        out.append(re.sub(r"\b[a-z]\w*", lambda m: names.setdefault(m.group(0), f"V{len(names)}"), str(l)))
    return tuple(sorted(out))


def _simplify_builtins(lits: frozenset[Literal]) -> tuple[frozenset[Literal] | None, list[str]]:
    """Evaluate ground built-in literals. Returns ``None`` if the clause is already true."""
    kept, notes = set(), []
    for l in lits:
        if is_builtin(l.atom):
            v = evaluate(l.atom)
            if v is not None:
                if v != l.positive:  # literal is false -> drop it
                    notes.append(f"prédicat intégré {l.atom} = {'vrai' if v else 'faux'} : littéral {l} supprimé")
                    continue
                return None, notes  # literal is true -> clause satisfied
        kept.add(l)
    return frozenset(kept), notes


def _is_tautology(lits: frozenset[Literal]) -> bool:
    return any(l.negate() in lits for l in lits)


def rule_clause(rule: Rule) -> frozenset[Literal]:
    """Clausal form of a Horn rule."""
    return frozenset([Literal(b, False) for b in rule.body] + [Literal(rule.head, True)])


def relevant_predicates(goal_predicates: set[str], rules: list[Rule]) -> set[str]:
    """Predicates reachable backwards from the goal through rule heads."""
    relevant, frontier = set(goal_predicates), list(goal_predicates)
    while frontier:
        p = frontier.pop()
        for r in rules:
            if r.head.predicate == p:
                for b in r.body:
                    if b.predicate not in relevant:
                        relevant.add(b.predicate)
                        frontier.append(b.predicate)
    return relevant


def refute(query: Atom | str, facts: set[Atom] | list[Atom], rules: list[Rule],
           max_steps: int = 2000, max_answers: int = 20) -> ResolutionResult:
    """Try to prove ``query`` from base ``facts`` and ``rules`` by resolution refutation."""
    goal = parse_atom(query) if isinstance(query, str) else query
    counter = itertools.count(1)
    rel = relevant_predicates({goal.predicate}, rules)

    initial: list[Clause] = []
    for f in sorted(facts, key=str):
        if f.predicate in rel:
            initial.append(Clause(next(counter), frozenset({Literal(f, True)}), "fait"))
    for r in rules:
        if r.head.predicate in rel:
            initial.append(Clause(next(counter), rule_clause(r), f"règle {r.id}"))

    qvars = sorted(term_vars(goal), key=lambda v: v.name)
    goal_lits = {Literal(goal, False)}
    if qvars:
        goal_lits.add(Literal(Atom(ANSWER, tuple(qvars)), True))
    goal_clause = Clause(next(counter), frozenset(goal_lits), "négation de la requête")
    initial.append(goal_clause)

    result = ResolutionResult(query=str(goal), proved=False, exhausted=False, initial_clauses=initial)
    usable = [c for c in initial if c is not goal_clause]
    index: dict[tuple[str, bool], list[Clause]] = {}
    for c in usable:
        for l in c.literals:
            index.setdefault((l.atom.predicate, l.positive), []).append(c)

    all_clauses: dict[int, Clause] = {c.id: c for c in initial}
    seen = {_canonical(c.literals) for c in initial}
    sos: list[tuple[int, int, Clause]] = [(len(goal_clause.literals), goal_clause.id, goal_clause)]
    first_success: Clause | None = None

    while sos and result.steps < max_steps:
        _, _, given = heapq.heappop(sos)
        result.steps += 1
        for lit in sorted(given.literals, key=str):
            if lit.atom.predicate == ANSWER or is_builtin(lit.atom):
                continue
            for other in list(index.get((lit.atom.predicate, not lit.positive), [])):
                renamed = rename_literals(other.literals)
                for olit in renamed:
                    if olit.positive == lit.positive or olit.atom.predicate != lit.atom.predicate:
                        continue
                    theta = unify(lit.atom, olit.atom)
                    if theta is None:
                        continue
                    raw = frozenset(subst_literal(l, theta) for l in (given.literals - {lit}) | (renamed - {olit}))
                    lits, notes = _simplify_builtins(raw)
                    if lits is None or _is_tautology(lits):
                        continue
                    key = _canonical(lits)
                    if key in seen:
                        continue
                    seen.add(key)
                    result.resolvents_generated += 1
                    shown = _display_theta(theta, given.literals | renamed)
                    child = Clause(next(counter), lits, "résolvante", (given.id, other.id),
                                   f"{_pretty(str(lit))} / {_pretty(str(olit))}", shown, tuple(notes))
                    all_clauses[child.id] = child
                    if child.is_empty() or child.is_answer_only():
                        result.proved = True
                        if child.is_answer_only():
                            for a in child.literals:
                                ans = {str(v): _pretty(str(t)) for v, t in zip(qvars, a.atom.args)}
                                if ans not in result.answers:
                                    result.answers.append(ans)
                        if first_success is None:
                            first_success = child
                        if not qvars or len(result.answers) >= max_answers:
                            result.proof = _proof(first_success, all_clauses)
                            return result
                        continue
                    heapq.heappush(sos, (len(lits), child.id, child))
                    # set of support: resolvents can also be resolved with later SOS clauses
                    for l in lits:
                        index.setdefault((l.atom.predicate, l.positive), []).append(child)

    result.exhausted = not sos
    if first_success is not None:
        result.proof = _proof(first_success, all_clauses)
    return result


def _display_theta(theta: Substitution, lits: frozenset[Literal]) -> str:
    vs: set[Var] = set()
    for l in lits:
        vs |= term_vars(l)
    items: list[tuple[str, str]] = []
    for v in vs:
        if v in theta:
            t: Term = substitute(v, theta)
            a, b = _pretty(str(v)), _pretty(str(t))
            if a != b:  # x__3/x__7 is a pure renaming: shown as x/x, so omitted
                items.append((a, b))
    return "{" + ", ".join(f"{a}/{b}" for a, b in sorted(set(items))) + "}" if items else "{} (renommage)"


def _proof(final: Clause, clauses: dict[int, Clause]) -> list[Clause]:
    """Ancestors of the final clause, in derivation order."""
    needed: set[int] = set()
    stack = [final.id]
    while stack:
        cid = stack.pop()
        if cid in needed:
            continue
        needed.add(cid)
        c = clauses[cid]
        if c.parents:
            stack.extend(c.parents)
    return [clauses[i] for i in sorted(needed) if clauses[i].parents is not None]
