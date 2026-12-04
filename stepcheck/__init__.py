"""
stepcheck/__init__.py - Automated Step-by-Step Math Exam Script Verifier.

Wraps the unmodified sat_logic_validator engine (expr_parser, truth_table,
simplifier, normal_forms, satisfiability, argument_checker).
"""

from stepcheck.error_classifier import classify_step_error
from stepcheck.marking import EvaluatorOverride, RubricConfig, grade_script, recompute_with_overrides
from stepcheck.rewrite_rules import compare_cited_law, identify_law, list_supported_laws, normalize_law_name
from stepcheck.set_translator import translate_boolean_expr, translate_set_expr
from stepcheck.step_checker import (
    check_deduction_entailment,
    check_equivalence_unsat,
    check_step_chain,
    safe_parse_step,
)

__all__ = [
    "identify_law",
    "normalize_law_name",
    "compare_cited_law",
    "list_supported_laws",
    "classify_step_error",
    "check_equivalence_unsat",
    "check_deduction_entailment",
    "check_step_chain",
    "safe_parse_step",
    "RubricConfig",
    "EvaluatorOverride",
    "grade_script",
    "recompute_with_overrides",
    "translate_set_expr",
    "translate_boolean_expr",
]
