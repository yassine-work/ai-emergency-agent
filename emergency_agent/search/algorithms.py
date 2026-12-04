"""Best-first graph search: Uniform Cost Search, A* and greedy best-first (Block 4).

UCS and A* share one best-first implementation and differ only in the
evaluation function:

* UCS: f(n) = g(n)
* A*:  f(n) = g(n) + h(n)   (h admissible and consistent -> optimal)

``greedy`` is a non-search reference: patients are served in priority order and
each takes its locally cheapest option, without backtracking (what a simple
first-come rule engine would do). It shows what search adds.
"""

from __future__ import annotations

import heapq
import itertools
import time
from typing import Callable, Literal

from emergency_agent.contracts import Allocation, SearchStats

from .problem import AllocationProblem, Option, State

Algorithm = Literal["ucs", "astar", "greedy"]


def solve(problem: AllocationProblem, algorithm: Algorithm = "astar",
          heuristic: Literal["dynamic", "static"] = "dynamic") -> Allocation:
    """Search for a minimum-cost allocation and return it with search statistics.

    ``heuristic`` selects the A* heuristic: ``dynamic`` (accounts for resources
    already used, more informed, more expensive per node) or ``static``
    (precomputed, cheaper, less informed). Both are admissible and consistent.
    """
    if algorithm == "greedy":
        return _greedy(problem)
    h: Callable[[State], float] = (lambda s: 0.0) if algorithm == "ucs" else (
        problem.heuristic if heuristic == "dynamic" else problem.static_heuristic)

    def f(g: float, s: State) -> float:
        return g + h(s)

    t0 = time.perf_counter()
    start = problem.initial_state()
    tie = itertools.count()
    frontier: list[tuple[float, int, float, State]] = [(f(0.0, start), next(tie), 0.0, start)]
    best_g: dict[State, float] = {start: 0.0}
    parent: dict[State, tuple[State, Option]] = {}
    closed: set[State] = set()
    stats = SearchStats(generated=1)
    goal: State | None = None
    while frontier:
        stats.max_frontier = max(stats.max_frontier, len(frontier))
        _, _, g, s = heapq.heappop(frontier)
        if s in closed or g > best_g.get(s, float("inf")):
            continue  # stale entry
        if problem.is_goal(s):
            goal = s
            break
        closed.add(s)
        stats.expanded += 1
        for option, s2 in problem.successors(s):
            g2 = g + option.cost
            stats.generated += 1
            if s2 in closed or g2 >= best_g.get(s2, float("inf")):
                continue
            best_g[s2] = g2
            parent[s2] = (s, option)
            heapq.heappush(frontier, (f(g2, s2), next(tie), g2, s2))
    stats.time_ms = (time.perf_counter() - t0) * 1000
    if goal is None:  # pragma: no cover - the "unmet" option always exists, so a goal is reachable
        raise RuntimeError("no allocation found")
    return _to_allocation(problem, goal, parent, best_g[goal], algorithm, stats)


def _greedy(problem: AllocationProblem) -> Allocation:
    """Myopic allocation: each patient (priority order) takes its cheapest option given what is left."""
    t0 = time.perf_counter()
    stats = SearchStats(generated=1)
    s = problem.initial_state()
    parent: dict[State, tuple[State, Option]] = {}
    g = 0.0
    while not problem.is_goal(s):
        succ = problem.successors(s)
        stats.expanded += 1
        stats.generated += len(succ)
        option, s2 = min(succ, key=lambda os: os[0].cost)
        parent[s2] = (s, option)
        g += option.cost
        s = s2
    stats.time_ms = (time.perf_counter() - t0) * 1000
    return _to_allocation(problem, s, parent, g, "greedy", stats)


def _to_allocation(problem: AllocationProblem, goal: State, parent: dict[State, tuple[State, Option]],
                   cost: float, algorithm: Algorithm, stats: SearchStats) -> Allocation:
    options: list[Option] = []
    s = goal
    while s in parent:
        s, opt = parent[s]
        options.append(opt)
    options.reverse()
    assignments, deferred, degraded, violations = {}, [], [], []
    for req, opt in zip(problem.order, options):
        pid = req.patient_id
        assignments[pid] = list(opt.resources)
        if opt.unmet:
            deferred.append(pid)
            violations.append(f"{pid} ({req.priority.value}) : besoin(s) non satisfait(s) : {', '.join(opt.unmet)}")
        if opt.degraded:
            degraded.append(pid)
        violations.extend(f"{pid} : {n}" for n in opt.notes)
    return Allocation(algorithm=algorithm, assignments=assignments, deferred=deferred, degraded=degraded,
                      cost=round(cost, 4), violations=violations, stats=stats)
