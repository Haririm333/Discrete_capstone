"""
grading/__init__.py - Automated Exam Grading Engine for Propositional Logic.

Wraps the existing sat_logic_validator engine without modifying any existing files.
"""

from grading.models import MAX_VARIABLES, GradeResult, check_variable_cap, safe_parse
from grading.normal_form_check import is_cnf, is_cnf_clause, is_dnf, is_dnf_term, is_literal
from grading.graders import (
    count_operators,
    generate_dpll_trace,
    grade_argument_validity,
    grade_equivalence,
    grade_find_model,
    grade_mcq_classify,
    grade_normal_form,
    grade_proof,
    grade_question,
    grade_simplify,
    grade_truth_table,
)
from grading.schemes import (
    SAT_SCALE_TABLE,
    SchemeConfig,
    apply_scheme_to_question,
    compute_exam_score,
    get_scheme,
    list_schemes,
)

__all__ = [
    "MAX_VARIABLES",
    "GradeResult",
    "check_variable_cap",
    "safe_parse",
    "is_literal",
    "is_cnf_clause",
    "is_cnf",
    "is_dnf_term",
    "is_dnf",
    "count_operators",
    "generate_dpll_trace",
    "grade_mcq_classify",
    "grade_truth_table",
    "grade_equivalence",
    "grade_argument_validity",
    "grade_find_model",
    "grade_normal_form",
    "grade_simplify",
    "grade_proof",
    "grade_question",
    "SAT_SCALE_TABLE",
    "SchemeConfig",
    "get_scheme",
    "list_schemes",
    "apply_scheme_to_question",
    "compute_exam_score",
]
