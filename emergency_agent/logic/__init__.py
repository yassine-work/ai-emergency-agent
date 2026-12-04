"""Block 2 - Knowledge Base, unification, forward-chaining deduction and resolution with traces.

Implemented from scratch (no logic library). Owner: E2.
"""

from .kb import Derivation, KnowledgeBase, Rule, atom_to_record, record_to_atom
from .parser import parse_atom, parse_rule
from .requirements import extract_requirements, patient_priority
from .resolution import ResolutionResult, refute
from .rules import RULE_SPECS, default_rules
from .terms import Atom, Const, Fn, Literal, Var, atom
from .unify import format_subst, unify, unify_terms

__all__ = [
    "Atom", "Const", "Derivation", "Fn", "KnowledgeBase", "Literal", "RULE_SPECS", "ResolutionResult",
    "Rule", "Var", "atom", "atom_to_record", "default_rules", "extract_requirements", "format_subst",
    "parse_atom", "parse_rule", "patient_priority", "record_to_atom", "refute", "unify", "unify_terms",
]
