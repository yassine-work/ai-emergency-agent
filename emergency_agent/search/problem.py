"""Resource allocation as a state-space search problem (Block 4).

Formulation
-----------
* **Patients** are decided one at a time in a fixed order: priority (Critical
  first), then waiting time (longest first), then id. The order only fixes
  *which* patient is decided next; it never forbids any allocation.
* **State** ``(k, used)``: the first ``k`` patients are decided and ``used`` is
  the set of resources committed so far. The future cost depends only on
  ``(k, used)``, so two paths reaching the same pair are the same state
  (graph search).
* **Initial state** ``(0, ∅)``. **Goal test**: ``k = n`` (every patient decided).
  Conflicts are impossible by construction (a used resource is never offered
  again). Coverage of critical needs is *not* a hard constraint: under shortage
  (two critical patients, one ICU bed) it would make the problem unsolvable.
  It is enforced through the cost, and reported as violations.
* **Actions**: give patient ``k`` an *option*. An option assigns, for each
  need, a compatible free resource, a degraded substitute (ICU need only), or
  nothing (unmet).
* **Transition**: ``(k, used) -> (k+1, used ∪ option.resources)``.
* **Step cost**: see ``Objectives`` (environment/objectives.py).

Symmetry breaking: interchangeable resources (same kind and specialty) are
offered only through their first free member in id order. This keeps every
distinct allocation reachable while removing permutations of identical beds or
nurses. Optimality is preserved because interchangeable resources have equal
costs, *except* when one of them is currently held by a patient: held resources
are then treated as distinct classes so continuity of care can be preferred.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from emergency_agent.contracts import HospitalState, Requirement, Resource, ResourceKind, ResourceNeed
from emergency_agent.environment.objectives import DEFAULT_OBJECTIVES, Objectives

State = tuple[int, frozenset[str]]


@dataclass(frozen=True)
class Option:
    """One way of serving a patient: resources used, step cost and explanation."""

    resources: tuple[str, ...]
    cost: float
    unmet: tuple[str, ...] = ()
    degraded: bool = False
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Choice:
    resources: tuple[str, ...]
    cost: float  # cost before priority weighting
    unmet: str | None = None
    degraded: bool = False
    note: str | None = None


class AllocationProblem:
    """Search problem built from the KB requirements and the current hospital state."""

    def __init__(self, state: HospitalState, requirements: list[Requirement],
                 objectives: Objectives = DEFAULT_OBJECTIVES) -> None:
        self.state = state
        self.obj = objectives
        self.resources: dict[str, Resource] = {r.id: r for r in state.resources if r.operational}
        self.holder: dict[str, str] = {a.resource_id: a.patient_id for a in state.assignments
                                       if a.resource_id in self.resources}
        wait = {p.id: state.time - p.arrival_time for p in state.patients}
        self.wait = wait
        self.order: list[Requirement] = sorted(
            requirements, key=lambda r: (-r.priority.rank, -wait.get(r.patient_id, 0), r.patient_id))
        self.priority = {r.patient_id: r.priority for r in requirements}
        self.n = len(self.order)
        self._cache: dict[State, list[Option]] = {}

    # ------------------------------------------------------------- formulation
    def initial_state(self) -> State:
        """No patient decided, no resource used."""
        return 0, frozenset()

    def is_goal(self, s: State) -> bool:
        """Every patient has been decided."""
        return s[0] == self.n

    def successors(self, s: State) -> list[tuple[Option, State]]:
        """All options for the next patient and the resulting states."""
        k, used = s
        if k >= self.n:
            return []
        return [(o, (k + 1, used | set(o.resources))) for o in self.options(k, used)]

    # ----------------------------------------------------------------- options
    def _free_classes(self, kinds: set[ResourceKind], used: frozenset[str], pid: str) -> list[Resource]:
        """One representative per interchangeable class among free resources of the given kinds."""
        reps: dict[tuple, Resource] = {}
        for rid in sorted(self.resources):
            r = self.resources[rid]
            if r.kind not in kinds or rid in used:
                continue
            holder = self.holder.get(rid)
            key = (r.kind, r.specialty, rid if holder else None)  # held resources stay distinct
            reps.setdefault(key, r)
        return list(reps.values())

    def _reassign_penalty(self, rid: str, pid: str) -> float:
        holder = self.holder.get(rid)
        if holder is None or holder == pid or holder not in self.priority:
            return 0.0
        return self.obj.reassignment_cost * self.obj.weight(self.priority[holder])

    def _usage(self, rid: str) -> float:
        return self.obj.usage_cost * self.obj.resource_scarcity[self.resources[rid].kind]

    def _choices(self, need: ResourceNeed, used: frozenset[str], pid: str, w: float) -> list[_Choice]:
        """Weighted-cost choices for one need (always includes 'unmet')."""
        o = self.obj
        unmet_cost = w * (o.unmet_need_penalty + o.waiting_cost * self.wait.get(pid, 0))
        out = [_Choice((), unmet_cost, unmet=need.kind.value)]
        if need.kind == ResourceKind.DOCTOR:
            for r in self._free_classes({ResourceKind.DOCTOR}, used, pid):
                c, note = self._usage(r.id) + self._reassign_penalty(r.id, pid), None
                if need.specialty is not None and r.specialty != need.specialty:
                    c += w * o.specialty_mismatch_cost
                    note = f"{r.id} ({r.specialty.value}) instead of a {need.specialty.value} specialist"
                elif need.specialty is None and r.specialty is not None and r.specialty.value != "general":
                    c += o.overqualification_cost
                out.append(_Choice((r.id,), c, note=note))
            return out
        for r in self._free_classes({need.kind}, used, pid):
            out.append(_Choice((r.id,), self._usage(r.id) + self._reassign_penalty(r.id, pid)))
        if need.kind == ResourceKind.ICU_BED:
            beds = self._free_classes({ResourceKind.ER_BED}, used, pid)
            monitors = self._free_classes({ResourceKind.MONITOR}, used, pid)
            for b in beds:
                base = self._usage(b.id) + self._reassign_penalty(b.id, pid)
                for m in monitors:
                    out.append(_Choice((b.id, m.id), base + self._usage(m.id) + self._reassign_penalty(m.id, pid)
                                       + w * o.icu_substitute_with_monitor_cost, degraded=True,
                                       note=f"ICU bed replaced by {b.id} + {m.id} (degraded mode)"))
                out.append(_Choice((b.id,), base + w * o.icu_substitute_bed_only_cost, degraded=True,
                                   note=f"ICU bed replaced by {b.id} without monitor (degraded mode)"))
        return out

    def options(self, k: int, used: frozenset[str]) -> list[Option]:
        """All conflict-free options for the k-th patient given the used resources (memoised)."""
        key = (k, used)
        if key not in self._cache:
            self._cache[key] = self._enumerate(k, used)
        return self._cache[key]

    def _enumerate(self, k: int, used: frozenset[str]) -> list[Option]:
        req = self.order[k]
        w = self.obj.weight(req.priority)
        per_need = [self._choices(n, used, req.patient_id, w) for n in req.needs]
        opts: list[Option] = []
        for combo in product(*per_need) if per_need else [()]:
            rids = [r for ch in combo for r in ch.resources]
            if len(rids) != len(set(rids)):
                continue  # one resource cannot serve two needs
            opts.append(Option(
                resources=tuple(rids),
                cost=sum(ch.cost for ch in combo),
                unmet=tuple(ch.unmet for ch in combo if ch.unmet),
                degraded=any(ch.degraded for ch in combo),
                notes=tuple(ch.note for ch in combo if ch.note),
            ))
        return opts

    # --------------------------------------------------------------- heuristic
    def heuristic(self, s: State) -> float:
        """Admissible and consistent estimate of the remaining cost.

        ``h(k, used) = Σ_{i ≥ k} min_option cost_i(option | used)``: every
        remaining patient picks its cheapest option *independently* among the
        currently free resources. This relaxation ignores conflicts between
        remaining patients, so it never overestimates (admissible). Since the
        free set only shrinks along a path and each step pays at least the
        minimum for its patient, ``h(n) ≤ c(n, n') + h(n')`` (consistent).
        """
        k, used = s
        return sum(min(o.cost for o in self.options(i, used)) for i in range(k, self.n))

    def static_heuristic(self, s: State) -> float:
        """Cheaper, less informed variant: minima computed once with *all* resources free.

        ``h_static(k) = Σ_{i ≥ k} min_option cost_i(option | ∅)``. Options with
        nothing used are a superset of options under any used set, so each
        minimum is a lower bound: admissible, and consistent by the same
        argument as ``heuristic``. Lookup is O(1) after a one-off precomputation.
        """
        if not hasattr(self, "_suffix"):
            mins = [min(o.cost for o in self.options(i, frozenset())) for i in range(self.n)]
            self._suffix = [sum(mins[i:]) for i in range(self.n + 1)]
        return self._suffix[s[0]]
