"""
tests_stepcheck/test_step_checker_and_marking.py - Equivalence (UNSAT), ECF marking,
partial credit, 10+ variable DPLL check, truth tables, and evaluator overrides.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import parse
from stepcheck.marking import RubricConfig, grade_script, recompute_with_overrides
from stepcheck.step_checker import check_deduction_entailment, check_equivalence_unsat


def test_equivalence_unsat_and_dpll_over_10_vars():
    # Equivalent: NOT(a <-> b) is UNSAT
    res_eq = check_equivalence_unsat(parse("~(p -> q)"), parse("p & ~q"))
    assert res_eq["equivalent"] is True
    assert res_eq["counterexample"] is None

    # Not equivalent: counterexample evaluated on both
    res_neq = check_equivalence_unsat(parse("~(p -> q)"), parse("~p & ~q"))
    assert res_neq["equivalent"] is False
    ce = res_neq["counterexample"]
    assert ce is not None
    assert res_neq["eval_a"] != res_neq["eval_b"]

    # 12 variables: exceeds truth-table 10-var cap, still solved cleanly by DPLL!
    vars_12 = " & ".join(f"x{i}" for i in range(1, 13))
    a12 = parse(f"~~({vars_12})")
    b12 = parse(vars_12)
    res_12 = check_equivalence_unsat(a12, b12)
    assert res_12["equivalent"] is True
    assert res_12["truth_table_evidence"] is None  # 10-var cap kept for truth tables


def test_deduction_entailment():
    ent_ok = check_deduction_entailment([parse("p -> q"), parse("p")], parse("q"))
    assert ent_ok["entails"] is True

    ent_bad = check_deduction_entailment([parse("p -> q"), parse("q")], parse("p"))
    assert ent_bad["entails"] is False
    assert ent_bad["counterexample"] == {"p": False, "q": True}


def test_ecf_error_carried_forward_and_overrides():
    q = {
        "id": "Q_ECF",
        "type": "equivalence_proof",
        "start_expr": "~(p -> q)",
        "answer_key": "p & ~q",
        "rubric": {
            "step_marks": 4.0,
            "method_marks": 2.0,
            "final_answer_marks": 2.0,
            "presentation_marks": 1.0,
            "unjustified_partial_ratio": 0.5,
        },
    }
    # Line 1: valid (~(~p | q))
    # Line 2: INVALID (~(~p) | ~q) -> slip
    # Line 3: VALID_JUSTIFIED under ECF (p | ~q, Double Negation of line 2)
    # Line 4: VALID_JUSTIFIED under ECF (~q | p, Commutative of line 3)
    lines = [
        {"line_num": 1, "formula": "~(~p | q)", "cited_law": "Implication Elimination"},
        {"line_num": 2, "formula": "~(~p) | ~q", "cited_law": "De Morgan"},
        {"line_num": 3, "formula": "p | ~q", "cited_law": "Double Negation"},
        {"line_num": 4, "formula": "~q | p", "cited_law": "Commutative"},
    ]
    res = grade_script(q, lines)
    assert res["ecf_used"] is True
    assert res["first_error_line"] == 2
    assert res["steps"][0]["verdict"] == "VALID_JUSTIFIED"
    assert res["steps"][1]["verdict"] == "INVALID"
    assert res["steps"][1]["marks_awarded"] == 0.0
    assert res["steps"][2]["verdict"] == "VALID_JUSTIFIED"
    assert res["steps"][2]["ecf_applied"] is True
    assert res["steps"][2]["marks_awarded"] == 1.0
    assert res["steps"][3]["verdict"] == "VALID_JUSTIFIED"
    assert res["steps"][3]["ecf_applied"] is True
    assert res["steps"][3]["marks_awarded"] == 1.0
    # 3 valid steps out of 4 => 3.0 step marks; final answer differs so 0 final marks
    assert res["breakdown"]["step_marks"] == 3.0
    assert res["breakdown"]["final_answer_marks"] == 0.0

    # Evaluator overrides line 2 to 0.5 with comment
    overridden = recompute_with_overrides(
        res,
        [{"line_num": 2, "marks_awarded": 0.5, "comment": "Minor sign slip"}],
        evaluator_note="Confirmed with partial credit.",
    )
    assert overridden["evaluator_confirmed"] is True
    assert overridden["breakdown"]["step_marks"] == 3.5
    assert overridden["steps"][1]["overridden"] is True
    assert overridden["steps"][1]["evaluator_comment"] == "Minor sign slip"


def test_truth_table_script_grading():
    q = {"id": "Q_TT", "type": "truth_table", "start_expr": "p & q", "rubric": {"step_marks": 4.0, "method_marks": 2.0, "final_answer_marks": 2.0, "presentation_marks": 1.0}}
    grid_ok = [["T"], ["F"], ["F"], ["F"]]
    res_ok = grade_script(q, [], truth_table_grid=grid_ok)
    assert res_ok["total_awarded"] == 9.0

    grid_bad = [["T"], ["T"], ["F"], ["F"]]
    res_bad = grade_script(q, [], truth_table_grid=grid_bad)
    assert res_bad["truth_table_details"]["first_wrong_cell"]["row"] == 2
    assert res_bad["total_awarded"] < 9.0
