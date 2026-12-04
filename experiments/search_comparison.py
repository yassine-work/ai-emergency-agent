"""Experimental comparison of UCS, A* and the greedy baseline on random allocation instances.

For each number of patients n and each seed, the three algorithms solve the same
instance. Measured: expanded/generated states, wall time, solution cost,
greedy optimality gap, and coverage of critical patients' needs.

Two cost settings are compared: the deployed lexicographic triage weights
(ratio 10) and an ablation with ratio-3 weights (non-lexicographic).

Run:  python experiments/search_comparison.py
Output: results/search/search_comparison.json and search_scaling.png
"""

from __future__ import annotations

import json
import statistics

from emergency_agent.config import RESULTS_DIR
from emergency_agent.contracts import RiskLevel
from emergency_agent.environment.objectives import Objectives
from emergency_agent.search import AllocationProblem, solve
from emergency_agent.search.instances import random_instance

SIZES = [3, 4, 5, 6, 7, 8, 9, 10]
SEEDS = list(range(10))
OUT = RESULTS_DIR / "search"
SETTINGS: dict[str, Objectives] = {
    "triage_ratio10": Objectives(),  # deployed weights (lexicographic triage)
    "ratio3_ablation": Objectives(priority_weight={RiskLevel.LOW: 1.0, RiskLevel.MEDIUM: 3.0,
                                                   RiskLevel.HIGH: 9.0, RiskLevel.CRITICAL: 27.0}),
}


def critical_coverage(alloc, reqs) -> float:
    """Fraction of critical patients whose needs are all met (degraded ICU counts as met)."""
    crit = [r.patient_id for r in reqs if r.priority == RiskLevel.CRITICAL]
    if not crit:
        return 1.0
    return sum(p not in alloc.deferred for p in crit) / len(crit)


def unmet_critical_needs(alloc, reqs) -> int:
    """Number of individual needs of critical patients left unmet (degraded ICU counts as met)."""
    crit = {r.patient_id for r in reqs if r.priority == RiskLevel.CRITICAL}
    total = 0
    for v in alloc.violations:
        pid = v.split(" ")[0]
        if pid in crit and "non satisfait" in v:
            total += len(v.split(" : ")[-1].split(", "))
    return total


def main() -> None:
    """Run the benchmark for every cost setting and save results and a figure."""
    out = {"sizes": SIZES, "seeds": SEEDS, "settings": {}}
    for name, objectives in SETTINGS.items():
        print(f"=== {name}")
        out["settings"][name] = run_setting(objectives)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "search_comparison.json").write_text(json.dumps(out, indent=1) + "\n")
    _plot(out["settings"]["triage_ratio10"]["summary"])


def run_setting(objectives: Objectives) -> dict:
    """Benchmark the algorithms on all instances with the given cost weights."""
    rows = []
    for n in SIZES:
        for seed in SEEDS:
            state, reqs = random_instance(n, seed=1000 * n + seed)
            res = {}
            for alg, kw in (("ucs", {}), ("astar", {}), ("astar_static", {"heuristic": "static"}), ("greedy", {})):
                a = solve(AllocationProblem(state, reqs, objectives), alg.replace("_static", ""), **kw)
                res[alg] = {"cost": a.cost, "expanded": a.stats.expanded, "generated": a.stats.generated,
                            "time_ms": a.stats.time_ms, "critical_coverage": critical_coverage(a, reqs),
                            "unmet_critical_needs": unmet_critical_needs(a, reqs)}
            rows.append({"n": n, "seed": seed, **res})
    summary = {}
    for n in SIZES:
        sub = [r for r in rows if r["n"] == n]
        s = {}
        for alg in ("ucs", "astar", "astar_static", "greedy"):
            s[alg] = {k: statistics.mean(r[alg][k] for r in sub) for k in ("expanded", "generated", "time_ms", "critical_coverage",
                                                                  "unmet_critical_needs")}
        gaps = [(r["greedy"]["cost"] - r["astar"]["cost"]) / max(r["astar"]["cost"], 1e-9) for r in sub]
        s["greedy_suboptimal_rate"] = sum(g > 1e-9 for g in gaps) / len(gaps)
        s["greedy_mean_gap_pct"] = 100 * statistics.mean(gaps)
        s["ucs_astar_same_cost"] = all(abs(r["ucs"]["cost"] - r["astar"]["cost"]) < 1e-6
                                       and abs(r["ucs"]["cost"] - r["astar_static"]["cost"]) < 1e-6 for r in sub)
        summary[n] = s
        print(f"n={n:2} expanded UCS={s['ucs']['expanded']:6.1f} A*dyn={s['astar']['expanded']:6.1f} "
              f"A*stat={s['astar_static']['expanded']:6.1f} | ms UCS={s['ucs']['time_ms']:5.1f} "
              f"A*dyn={s['astar']['time_ms']:5.1f} A*stat={s['astar_static']['time_ms']:5.1f} | greedy subopt "
              f"{100 * s['greedy_suboptimal_rate']:.0f}% gap {s['greedy_mean_gap_pct']:.1f}% crit.cov "
              f"{s['greedy']['critical_coverage']:.2f} vs {s['astar']['critical_coverage']:.2f} unmet crit "
              f"{s['greedy']['unmet_critical_needs']:.1f} vs {s['astar']['unmet_critical_needs']:.1f} | "
              f"same cost: {s['ucs_astar_same_cost']}")
    return {"summary": summary, "rows": rows}


def _plot(summary: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for alg, label, style in (("ucs", "UCS", "o-"), ("astar", "A* (h dynamique)", "s-"),
                              ("astar_static", "A* (h statique)", "^--")):
        axes[0].plot(SIZES, [summary[n][alg]["expanded"] for n in SIZES], style, label=label)
        axes[1].plot(SIZES, [summary[n][alg]["time_ms"] for n in SIZES], style, label=label)
    axes[0].set_yscale("log")
    axes[1].set_yscale("log")
    axes[0].set_ylabel("États développés (moyenne)")
    axes[1].set_ylabel("Temps (ms, moyenne)")
    for ax in axes:
        ax.set_xlabel("Nombre de patients")
        ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "search_scaling.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
