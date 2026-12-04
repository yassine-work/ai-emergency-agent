"""Run the three demonstration scenarios and record their journals (plan B for the live demo).

Run:  python scripts/run_scenarios.py
Output: results/scenarios/<name>.log (readable journal) and <name>.json (decision traces)
"""

from __future__ import annotations

import json

from emergency_agent.agent import run_scenario
from emergency_agent.config import RESULTS_DIR, SCENARIOS_DIR
from emergency_agent.contracts import load_scenario

SCENARIOS = ["s1_reference", "s2_new_critical_icu_down", "s3_p1_deterioration"]


def main() -> None:
    """Run every scenario with A* and save its log and traces."""
    out = RESULTS_DIR / "scenarios"
    out.mkdir(parents=True, exist_ok=True)
    for name in SCENARIOS:
        agent = run_scenario(load_scenario(SCENARIOS_DIR / f"{name}.json"))
        (out / f"{name}.log").write_text(agent.log.text() + "\n", encoding="utf-8")
        traces = [t.model_dump(mode="json") for t in agent.traces]
        (out / f"{name}.json").write_text(json.dumps(traces, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        replans = [t.replan_reason for t in agent.traces[1:]]
        print(f"{name}: {len(agent.traces)} cycles, {len(agent.executed)} actions, replans: {replans}")


if __name__ == "__main__":
    main()
