"""
tests_logicgrade/test_graders.py - Unit tests for all 8 propositional logic graders and edge cases.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import parse
from grading.graders import (
    grade_argument_validity,
    grade_equivalence,
    grade_find_model,
    grade_mcq_classify,
    grade_normal_form,
    grade_proof,
    grade_simplify,
    grade_truth_table,
)
from grading.normal_form_check import is_cnf, is_dnf


def test_mcq_classify_all_cases():
    q_taut = {"type": "mcq_classify", "expression": "p | ~p"}
    assert grade_mcq_classify(q_taut, "Tautology", 4.0).verdict == "correct"
    assert grade_mcq_classify(q_taut, "Contradiction", 4.0).verdict == "incorrect"
    assert grade_mcq_classify(q_taut, "", 4.0).verdict == "unattempted"

    q_cont = {"type": "mcq_classify", "expression": "p & ~p"}
    res_c = grade_mcq_classify(q_cont, "Contradiction", 4.0)
    assert res_c.verdict == "correct"
    assert "dpll_trace" in res_c.details

    q_sat = {"type": "mcq_classify", "expression": "p -> q"}
    assert grade_mcq_classify(q_sat, "Contingency", 4.0).verdict == "correct"
    assert grade_mcq_classify(q_sat, "Satisfiable", 4.0).verdict == "correct"


def test_truth_table_exact_partial_and_first_wrong_cell():
    q = {"type": "truth_table", "expression": "(p -> q) & p"}
    # Rows (T,T), (T,F), (F,T), (F,F); cols: [p -> q, (p -> q) & p]
    exact = [
        ["T", "T"],
        ["F", "F"],
        ["T", "F"],
        ["T", "F"],
    ]
    res_ok = grade_truth_table(q, exact, 4.0)
    assert res_ok.verdict == "correct"
    assert res_ok.marks_awarded == 4.0

    # Flip row 2, col 0 ('p -> q' at p=T, q=F should be F, put T)
    one_wrong = [
        ["T", "T"],
        ["T", "F"],
        ["T", "F"],
        ["T", "F"],
    ]
    res_part = grade_truth_table(q, one_wrong, 4.0)
    assert res_part.verdict == "partial"
    assert res_part.marks_awarded == 3.5  # 7/8 cells * 4.0
    fw = res_part.details["first_wrong_cell"]
    assert fw["row_1based"] == 2
    assert fw["column_name"] == "p -> q"
    assert fw["expected"] == "F"
    assert fw["actual"] == "T"
    assert "p -> q" in res_part.explanation

    # Blank grid
    assert grade_truth_table(q, [], 4.0).verdict == "unattempted"
    assert grade_truth_table(q, [["", ""], ["", ""], ["", ""], ["", ""]], 4.0).verdict == "unattempted"


def test_equivalence_grader():
    q_eq = {"type": "equivalence", "expr_a": "p -> q", "expr_b": "~p | q"}
    assert grade_equivalence(q_eq, "Yes", 4.0).verdict == "correct"
    assert grade_equivalence(q_eq, "No", 4.0).verdict == "incorrect"

    q_neq = {"type": "equivalence", "expr_a": "p -> q", "expr_b": "q -> p"}
    res_yes = grade_equivalence(q_neq, "Yes", 4.0)
    assert res_yes.verdict == "incorrect"
    assert res_yes.details["counterexample"] is not None

    res_no = grade_equivalence(q_neq, "No", 4.0)
    assert res_no.verdict == "correct"


def test_argument_validity_and_any_valid_counterexample():
    q_valid = {"type": "argument_validity", "premises": ["p -> q", "p"], "conclusion": "q"}
    res_v = grade_argument_validity(q_valid, {"verdict": "Valid"}, 4.0)
    assert res_v.verdict == "correct"
    assert res_v.marks_awarded == 4.0
    assert len(res_v.details["proof_steps"]) > 0

    # Invalid argument with MULTIPLE valid counterexamples: p -> q |- q
    # Counterexamples: {p=F, q=F} makes (F->F)=T and q=F!
    q_invalid_multi = {"type": "argument_validity", "premises": ["p -> q"], "conclusion": "q"}
    res_ce = grade_argument_validity(
        q_invalid_multi,
        {"verdict": "Invalid", "counterexample": {"p": False, "q": False}},
        4.0,
    )
    assert res_ce.verdict == "correct"
    assert res_ce.marks_awarded == 4.0

    # Invalid without counterexample -> partial
    res_no_ce = grade_argument_validity(q_invalid_multi, {"verdict": "Invalid"}, 4.0)
    assert res_no_ce.verdict == "partial"
    assert res_no_ce.marks_awarded == 2.0

    # Invalid with wrong counterexample -> partial with reason
    res_bad_ce = grade_argument_validity(
        q_invalid_multi,
        {"verdict": "Invalid", "counterexample": {"p": True, "q": False}},
        4.0,
    )
    assert res_bad_ce.verdict == "partial"
    assert "evaluate to False" in res_bad_ce.explanation


def test_find_model_accepts_any_satisfying_assignment():
    q = {"type": "find_model", "expression": "p <-> q"}
    # Both {p=T, q=T} and {p=F, q=F} satisfy p <-> q
    r1 = grade_find_model(q, {"p": True, "q": True}, 4.0)
    r2 = grade_find_model(q, "p=F, q=F", 4.0)
    assert r1.verdict == "correct"
    assert r2.verdict == "correct"
    assert "dpll_trace" in r1.details

    r_bad = grade_find_model(q, "p=T, q=F", 4.0)
    assert r_bad.verdict == "incorrect"


def test_normal_form_structural_and_equivalent_grading():
    assert is_cnf(parse("(p | ~q) & (r | s)"))
    assert not is_cnf(parse("(p & q) | r"))
    assert not is_cnf(parse("p -> q"))
    assert not is_cnf(parse("~~p"))

    assert is_dnf(parse("(p & ~q) | (r & s)"))
    assert not is_dnf(parse("(p | q) & r"))

    q_cnf = {"type": "normal_form", "expression": "(p -> q) & p", "target_form": "CNF"}
    # Equivalent-but-different ordering earns 100%
    r_full = grade_normal_form(q_cnf, "p & (q | ~p)", 4.0)
    assert r_full.verdict == "correct"
    assert r_full.marks_awarded == 4.0

    # Equivalent but NOT CNF -> 50%
    r_not_struct = grade_normal_form(q_cnf, "(p -> q) & p", 4.0)
    assert r_not_struct.verdict == "partial"
    assert r_not_struct.marks_awarded == 2.0
    assert r_not_struct.details["structural_ok"] is False
    assert r_not_struct.details["equivalence_ok"] is True

    # Structurally CNF but NOT equivalent -> 50%
    r_not_equiv = grade_normal_form(q_cnf, "(p | q) & ~p", 4.0)
    assert r_not_equiv.verdict == "partial"
    assert r_not_equiv.marks_awarded == 2.0
    assert r_not_equiv.details["structural_ok"] is True
    assert r_not_equiv.details["equivalence_ok"] is False


def test_simplify_equivalent_and_operator_reduction():
    q = {"type": "simplify", "expression": "~~(p & q)"}
    # p & q has 1 op < 3 ops
    r_ok = grade_simplify(q, "q & p", 4.0)
    assert r_ok.verdict == "correct"
    assert r_ok.marks_awarded == 4.0

    # Equivalent but NOT fewer operators (e.g. ~~(p & q) repeated = 3 ops)
    r_not_fewer = grade_simplify(q, "~~(p & q)", 4.0)
    assert r_not_fewer.verdict == "partial"
    assert r_not_fewer.marks_awarded == 2.0
    assert r_not_fewer.details["fewer_operators"] is False


def test_proof_all_7_rules_and_partial_and_errors():
    # Multi-step: HS + MP
    q = {"type": "proof", "premises": ["p -> q", "q -> r", "p"], "conclusion": "r"}
    valid_proof = (
        "1. p -> q | Premise | -\n"
        "2. q -> r | Premise | -\n"
        "3. p | Premise | -\n"
        "4. p -> r | Hypothetical Syllogism | 1, 2\n"
        "5. r | Modus Ponens | 4, 3"
    )
    r_ok = grade_proof(q, valid_proof, 4.0)
    assert r_ok.verdict == "correct"
    assert r_ok.marks_awarded == 4.0

    # Partial proof (valid step 4, conclusion not yet derived)
    partial_proof = (
        "1. p -> q | Premise | -\n"
        "2. q -> r | Premise | -\n"
        "3. p | Premise | -\n"
        "4. p -> r | Hypothetical Syllogism | 1, 2"
    )
    r_part = grade_proof(q, partial_proof, 4.0)
    assert r_part.verdict == "partial"
    assert 0.0 < r_part.marks_awarded < 4.0

    # Invalid rule line caught
    bad_proof = (
        "1. p -> q | Premise | -\n"
        "2. q -> r | Premise | -\n"
        "3. p | Premise | -\n"
        "4. r | Modus Ponens | 1, 3"  # wrong: 1 & 3 give q, not r
    )
    r_bad = grade_proof(q, bad_proof, 4.0)
    assert r_bad.verdict == "incorrect"
    assert r_bad.details["failed_rule_line"]["line_num"] == 4

    # Test Simplification, Double Negation, Modus Tollens, Disjunctive Syllogism, Conjunction
    q_combo = {"type": "proof", "premises": ["p & ~~q", "q -> r", "~r | s"], "conclusion": "p & s"}
    combo_proof = (
        "1. p & ~~q | Premise | -\n"
        "2. q -> r | Premise | -\n"
        "3. ~r | s | Premise | -\n"
        "4. p | Simplification | 1\n"
        "5. ~~q | Simplification | 1\n"
        "6. q | Double Negation | 5\n"
        "7. r | Modus Ponens | 2, 6\n"
        "8. s | Disjunctive Syllogism | 3, 7\n"
        "9. p & s | Conjunction | 4, 8"
    )
    r_combo = grade_proof(q_combo, combo_proof, 5.0)
    assert r_combo.verdict == "correct"
    assert r_combo.marks_awarded == 5.0

    q_mt = {"type": "proof", "premises": ["p -> q", "~q"], "conclusion": "~p"}
    r_mt = grade_proof(q_mt, "1. p -> q | Premise | -\n2. ~q | Premise | -\n3. ~p | MT | 1, 2", 4.0)
    assert r_mt.verdict == "correct"


def test_edge_cases_syntax_errors_and_10_variable_cap():
    # Syntax error with 1-based column
    q_nf = {"type": "normal_form", "expression": "p & q", "target_form": "CNF"}
    r_syn = grade_normal_form(q_nf, "p & @ q", 4.0)
    assert r_syn.verdict == "syntax_error"
    assert r_syn.details["parse_error_col"] == 5
    assert "column 5" in r_syn.explanation

    r_unclosed = grade_simplify({"type": "simplify", "expression": "~~p"}, "(p & q", 4.0)
    assert r_unclosed.verdict == "syntax_error"
    assert r_unclosed.details["parse_error_col"] == 1
    assert "column 1" in r_unclosed.explanation

    # 11 variables triggers 10-variable safety cap
    eleven = " & ".join(f"v{i}" for i in range(1, 12))
    r_cap1 = grade_mcq_classify({"type": "mcq_classify", "expression": eleven}, "Contingency", 4.0)
    assert r_cap1.verdict == "limit_exceeded"
    assert "10-variable" in r_cap1.explanation

    r_cap2 = grade_equivalence({"type": "equivalence", "expr_a": " & ".join(f"a{i}" for i in range(1, 7)), "expr_b": " & ".join(f"b{i}" for i in range(1, 7))}, "No", 4.0)
    assert r_cap2.verdict == "limit_exceeded"
