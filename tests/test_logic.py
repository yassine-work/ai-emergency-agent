"""Block 2 tests: parser, unification, forward chaining, resolution, requirement extraction."""

from __future__ import annotations

import pytest

from emergency_agent.config import SCENARIOS_DIR
from emergency_agent.contracts import FactOrigin, ResourceKind, RiskLevel, Specialty, load_scenario
from emergency_agent.environment import state_to_facts
from emergency_agent.logic import (
    Const,
    Fn,
    KnowledgeBase,
    Rule,
    Var,
    default_rules,
    extract_requirements,
    parse_atom,
    parse_rule,
    refute,
    unify,
    unify_terms,
)
from emergency_agent.logic.unify import subst_atom

x, y = Var("x"), Var("y")


# ----------------------------------------------------------------- parsing
def test_parser_variables_and_constants() -> None:
    a = parse_atom("DL_Risk(x, Critical, 0.91)")
    assert a.args == (Var("x"), Const("Critical"), Const(0.91))
    body, head = parse_rule("ChestPain(x) ∧ LowBloodPressure(x) → HighRisk(x)")
    assert [b.predicate for b in body] == ["ChestPain", "LowBloodPressure"] and head.predicate == "HighRisk"


@pytest.mark.parametrize("bad", ["highRisk(x)", "HighRisk(x", "A(x) -> ", "A(x) B(x)"])
def test_parser_rejects_malformed_input(bad: str) -> None:
    with pytest.raises(SyntaxError):
        parse_rule(bad) if "->" in bad else parse_atom(bad)


# ------------------------------------------------------------- unification
def test_unification_statement_example() -> None:
    theta = unify(parse_atom("RequiresSpecialist(x,Cardiology)"), parse_atom("RequiresSpecialist(P1,Cardiology)"))
    assert theta == {x: Const("P1")}


def test_unification_failures() -> None:
    assert unify(parse_atom("Specialty(x,Cardiology)"), parse_atom("Specialty(D2,General)")) is None
    assert unify(parse_atom("P(x)"), parse_atom("Q(x)")) is None
    assert unify(parse_atom("P(x)"), parse_atom("P(x,y)")) is None


def test_unification_shared_variable_and_chain() -> None:
    a, b = parse_atom("P(x,x)"), parse_atom("P(y,A)")
    theta = unify(a, b)
    assert theta is not None
    assert subst_atom(a, theta) == subst_atom(b, theta) == parse_atom("P(A,A)")
    assert unify(parse_atom("P(x,x)"), parse_atom("P(A,B)")) is None


def test_occurs_check() -> None:
    assert unify_terms(x, Fn("f", (x,))) is None
    assert unify_terms(Fn("f", (x,)), Fn("f", (Fn("g", (y,)),))) == {x: Fn("g", (y,))}


def test_numbers_unify_by_value() -> None:
    assert unify(parse_atom("Temperature(P1,39)"), parse_atom("Temperature(P1,39.0)")) == {}


# ---------------------------------------------------------- forward chaining
def _kb(*facts: str, rules: list[Rule] | None = None) -> KnowledgeBase:
    kb = KnowledgeBase(rules=rules if rules is not None else default_rules())
    for f in facts:
        kb.tell(f)
    return kb


def test_statement_chain_is_derived_not_inserted() -> None:
    kb = _kb("HasSymptom(P1,ChestPain)", "SystolicBP(P1,85)")
    assert not kb.holds("HighRisk(P1)")
    trace = kb.infer()
    assert kb.holds("HighRisk(P1)") and kb.holds("RequiresUrgentEvaluation(P1)")
    assert any(d.rule_id == "R10" and str(d.fact) == "HighRisk(P1)" for d in trace)


def test_derived_facts_cannot_be_told() -> None:
    kb = _kb()
    with pytest.raises(ValueError):
        kb.tell("HighRisk(P1)", FactOrigin.DERIVED)
    with pytest.raises(ValueError):
        kb.tell(parse_atom("HighRisk(x)"))


def test_dl_evidence_leads_to_icu() -> None:
    kb = _kb()
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    kb.infer()
    assert kb.holds("CriticalRisk(P1)") and kb.holds("RequiresICU(P1)")


def test_low_confidence_evidence_is_ignored() -> None:
    kb = _kb()
    kb.tell("DL_Risk(P1,Critical,0.55)", FactOrigin.DL)
    kb.infer()
    assert not kb.holds("CriticalRisk(P1)")


def test_retraction_and_recomputation_is_non_monotonic() -> None:
    kb = _kb()
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    kb.infer()
    assert kb.holds("RequiresICU(P1)")
    assert kb.retract_where(origin=FactOrigin.DL, subject="P1") == 1
    kb.infer()
    assert not kb.holds("RequiresICU(P1)")


def test_unsafe_rule_is_rejected() -> None:
    with pytest.raises(ValueError):
        Rule.parse("BAD", "Patient(x) -> Assigned(x,y)")
    with pytest.raises(ValueError):
        Rule.parse("BAD2", "Patient(x) & Less(v,3) -> Low(x)")


def test_explain_produces_proof_tree() -> None:
    kb = _kb()
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    kb.infer()
    lines = kb.explain("RequiresICU(P1)")
    assert lines[0].startswith("RequiresICU(P1)") and "R20" in lines[0]
    assert any("DL_Risk(P1,Critical,0.91)" in l and "dl" in l for l in lines)


def test_query_returns_substitutions() -> None:
    kb = _kb("DL_Risk(P1,Critical,0.91)", "DL_Risk(P4,Critical,0.95)")
    kb.infer()
    found = sorted(str(t[Var("p")]) for t in kb.query("RequiresICU(p)"))
    assert found == ["P1", "P4"]


# --------------------------------------------------------------- resolution
def test_resolution_proves_statement_query_with_trace() -> None:
    kb = _kb()
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    res = refute("RequiresICU(P1)", set(kb.base_facts()), kb.rules)
    assert res.proved and res.status == "proved"
    text = "\n".join(res.trace())
    assert "□" in text and "θ = {x/P1}" in text and "GreaterEq(0.91,0.7)" in text


def test_resolution_reports_non_entailment() -> None:
    kb = _kb("HasSymptom(P3,AbdominalPain)", "OxygenSaturation(P3,99)")
    res = refute("RequiresICU(P3)", set(kb.base_facts()), kb.rules)
    assert not res.proved and res.status == "not entailed"


def test_resolution_answer_extraction() -> None:
    kb = _kb("OxygenSaturation(P2,80)", "OxygenSaturation(P3,99)")
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    res = refute("RequiresICU(x)", set(kb.base_facts()), kb.rules)
    assert sorted(a["x"] for a in res.answers) == ["P1", "P2"]


def test_resolution_agrees_with_forward_chaining_on_reference_scenario() -> None:
    """Soundness/completeness cross-check: both engines must give the same answers."""
    state = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state
    kb = KnowledgeBase(rules=default_rules())
    kb.tell_records(state_to_facts(state))
    kb.tell("ML_Risk(P1,High,0.87)", FactOrigin.ML)
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    kb.infer()
    for pred in ["RequiresICU", "HighRisk", "MediumRisk", "RequiresDoctor", "RequiresExamination"]:
        for pid in ["P1", "P2", "P3"]:
            query = f"{pred}({pid})"
            assert refute(query, set(kb.base_facts()), kb.rules).proved == kb.holds(query), query


# ---------------------------------------------------- requirement extraction
def test_requirements_on_reference_scenario() -> None:
    state = load_scenario(SCENARIOS_DIR / "s1_reference.json").initial_state
    kb = KnowledgeBase(rules=default_rules())
    kb.tell_records(state_to_facts(state))
    kb.tell("DL_Risk(P1,Critical,0.91)", FactOrigin.DL)
    kb.tell("ML_Risk(P1,High,0.87)", FactOrigin.ML)
    kb.infer()
    reqs = {r.patient_id: r for r in extract_requirements(kb, ["P1", "P2", "P3"])}
    p1 = {(n.kind, n.specialty) for n in reqs["P1"].needs}
    assert reqs["P1"].priority == RiskLevel.CRITICAL
    assert (ResourceKind.ICU_BED, None) in p1 and (ResourceKind.DOCTOR, Specialty.CARDIOLOGY) in p1
    assert (ResourceKind.ER_BED, None) not in p1  # ICU dominates ER bed
    assert (ResourceKind.MONITOR, None) not in p1  # ICU bed includes monitoring
    assert {n.kind for n in reqs["P2"].needs} == {ResourceKind.ER_BED, ResourceKind.DOCTOR}
    assert [n.kind for n in reqs["P3"].needs] == [ResourceKind.EXAM_ROOM]
    assert "RequiresICU(P1)" in reqs["P1"].justification
