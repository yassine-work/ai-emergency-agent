"""Export JSON Schemas of the shared contracts to docs/schemas (documentation of the interfaces).

Run:  python scripts/export_schemas.py
"""

from __future__ import annotations

import json

from pydantic import BaseModel, TypeAdapter

from emergency_agent.config import ROOT_DIR
from emergency_agent.contracts import (
    Allocation,
    DecisionTrace,
    Event,
    FactRecord,
    HospitalState,
    Patient,
    Plan,
    Prediction,
    Requirement,
    Resource,
    Scenario,
)

MODELS: dict[str, type[BaseModel]] = {
    "patient": Patient,
    "resource": Resource,
    "hospital_state": HospitalState,
    "prediction": Prediction,
    "fact": FactRecord,
    "requirement": Requirement,
    "allocation": Allocation,
    "plan": Plan,
    "decision_trace": DecisionTrace,
    "scenario": Scenario,
}


def main() -> None:
    """Write one ``<name>.schema.json`` file per contract."""
    out = ROOT_DIR / "docs" / "schemas"
    out.mkdir(parents=True, exist_ok=True)
    schemas = {name: model.model_json_schema() for name, model in MODELS.items()}
    schemas["event"] = TypeAdapter(Event).json_schema()
    for name, schema in schemas.items():
        (out / f"{name}.schema.json").write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        print(f"written docs/schemas/{name}.schema.json")


if __name__ == "__main__":
    main()
