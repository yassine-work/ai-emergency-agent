"""Command-line interface (structured JSON input -> KB facts -> agent decisions).

Examples::

    python -m emergency_agent.interface.cli run scenarios/s2_new_critical_icu_down.json
    python -m emergency_agent.interface.cli facts scenarios/s1_reference.json
    python -m emergency_agent.interface.cli prove scenarios/s1_reference.json "RequiresICU(P1)"
    python -m emergency_agent.interface.cli prove scenarios/s1_reference.json "RequiresICU(x)"

Any JSON file following ``docs/schemas/scenario.schema.json`` can be used: the
input is validated (pydantic), converted into ``HospitalState`` / events, then
into symbolic facts.
"""

from __future__ import annotations

import argparse
import sys

from pydantic import ValidationError

from emergency_agent import DISCLAIMER
from emergency_agent.contracts import Scenario, load_scenario
from emergency_agent.environment import state_to_facts


def _load(path: str) -> Scenario:
    try:
        return load_scenario(path)
    except ValidationError as exc:
        print(f"Invalid JSON input ({path}):\n{exc}", file=sys.stderr)
        raise SystemExit(2) from exc


def cmd_run(args: argparse.Namespace) -> None:
    """Run a scenario end to end and stream the agent journal."""
    from emergency_agent.agent import EmergencyAgent

    sc = _load(args.scenario)
    agent = EmergencyAgent.with_trained_models(sc.initial_state, algorithm=args.algorithm)
    agent.log.echo = True
    agent.log.show_full_proofs = not args.short
    agent.log.title(sc.name, sc.description)
    agent.run(list(sc.events))


def cmd_facts(args: argparse.Namespace) -> None:
    """Print the perception facts produced from the initial state."""
    sc = _load(args.scenario)
    print(f"⚠ {DISCLAIMER}")
    for f in state_to_facts(sc.initial_state):
        print(f)


def cmd_prove(args: argparse.Namespace) -> None:
    """Predict, reason, then prove a query by resolution and explain it by forward chaining."""
    from emergency_agent.agent import EmergencyAgent
    from emergency_agent.logic import parse_atom, refute

    sc = _load(args.scenario)
    agent = EmergencyAgent.with_trained_models(sc.initial_state)
    agent.start()
    query = parse_atom(args.query)
    print(f"⚠ {DISCLAIMER}\n")
    res = refute(query, set(agent.kb.base_facts()), agent.kb.rules)
    print("\n".join(res.trace()))
    if query.is_ground() and agent.kb.holds(query):
        print("\nExplanation by forward chaining (proof tree):")
        print("\n".join(agent.kb.explain(query)))


def main(argv: list[str] | None = None) -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="emergency-agent", description=DISCLAIMER)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="run a JSON scenario end to end")
    p.add_argument("scenario")
    p.add_argument("--algorithm", choices=["astar", "ucs", "greedy"], default="astar")
    p.add_argument("--short", action="store_true", help="shortened resolution traces")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("facts", help="show the KB facts produced from the JSON")
    p.add_argument("scenario")
    p.set_defaults(func=cmd_facts)
    p = sub.add_parser("prove", help="prove a query by resolution (e.g. 'RequiresICU(P1)')")
    p.add_argument("scenario")
    p.add_argument("query")
    p.set_defaults(func=cmd_prove)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
