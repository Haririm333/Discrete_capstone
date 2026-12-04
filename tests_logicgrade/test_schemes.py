"""
tests_logicgrade/test_schemes.py - Hand-calculated unit tests for all 5 marking schemes:
NEET, JEE, SAT, BOARD, and CUSTOM.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from grading.models import GradeResult
from grading.schemes import apply_scheme_to_question, compute_exam_score, get_scheme, scale_sat_section


def test_neet_scheme_hand_calculated():
    """
    NEET: +4 correct, -1 wrong, 0 unattempted.
    Suppose 4 questions: 2 correct (+8), 1 wrong (-1), 1 unattempted (0) -> Total = 7 / 16.
    """
    scheme = get_scheme("NEET")
    q = {"id": "Q1", "type": "mcq_classify", "section": "A", "topics": ["dpll"]}

    r_cor = apply_scheme_to_question(scheme, q, GradeResult(4.0, 4.0, "correct", "ok"))
    r_wrg = apply_scheme_to_question(scheme, q, GradeResult(0.0, 4.0, "incorrect", "bad"))
    r_una = apply_scheme_to_question(scheme, q, GradeResult(0.0, 4.0, "unattempted", "blank"))

    assert r_cor.marks_awarded == 4.0
    assert r_wrg.marks_awarded == -1.0
    assert r_una.marks_awarded == 0.0

    agg = compute_exam_score(
        scheme,
        [
            {"question": q, "result": r_cor, "time_spent_sec": 10},
            {"question": q, "result": r_cor, "time_spent_sec": 20},
            {"question": q, "result": r_wrg, "time_spent_sec": 15},
            {"question": q, "result": r_una, "time_spent_sec": 5},
        ],
    )
    assert agg["total_score"] == 7.0
    assert agg["max_score"] == 16.0
    assert agg["attempted"] == 3
    assert agg["accuracy"] == 66.67
    assert agg["attempt_rate"] == 75.0


def test_jee_scheme_single_numerical_and_multiselect():
    """
    JEE:
      - single_correct: +4 correct, -1 wrong
      - numerical (truth_table): +4 all right, 0 partial/wrong (no negative!)
      - multi_select (proof): +1 per valid step (up to +4 on completion), -2 if any wrong step
    Hand-calculated total:
      Q1 (single, correct)     = +4
      Q2 (single, wrong)       = -1
      Q3 (numerical, partial)  =  0
      Q4 (proof, 2 valid steps, 0 invalid, not finished) = +2
      Q5 (proof, 1 invalid line) = -2
      Total = 4 - 1 + 0 + 2 - 2 = 3 / 20
    """
    scheme = get_scheme("JEE")
    q_single = {"id": "Q1", "type": "mcq_classify", "section": "A"}
    q_num = {"id": "Q3", "type": "truth_table", "section": "A"}
    q_proof = {"id": "Q4", "type": "proof", "section": "B"}

    r1 = apply_scheme_to_question(scheme, q_single, GradeResult(4.0, 4.0, "correct", "ok"))
    r2 = apply_scheme_to_question(scheme, q_single, GradeResult(0.0, 4.0, "incorrect", "wrong"))
    r3 = apply_scheme_to_question(scheme, q_num, GradeResult(3.0, 4.0, "partial", "6/8 cells"))
    r4 = apply_scheme_to_question(
        scheme,
        q_proof,
        GradeResult(2.0, 4.0, "partial", "2 valid steps", {"valid_derived_steps": 2, "invalid_lines": 0, "conclusion_reached": False}),
    )
    r5 = apply_scheme_to_question(
        scheme,
        q_proof,
        GradeResult(0.0, 4.0, "incorrect", "failed step", {"valid_derived_steps": 1, "invalid_lines": 1, "conclusion_reached": False}),
    )

    assert r1.marks_awarded == 4.0
    assert r2.marks_awarded == -1.0
    assert r3.marks_awarded == 0.0
    assert r4.marks_awarded == 2.0
    assert r5.marks_awarded == -2.0

    agg = compute_exam_score(
        scheme,
        [
            {"question": q_single, "result": r1},
            {"question": q_single, "result": r2},
            {"question": q_num, "result": r3},
            {"question": q_proof, "result": r4},
            {"question": q_proof, "result": r5},
        ],
    )
    assert agg["total_score"] == 3.0
    assert agg["max_score"] == 20.0


def test_sat_scheme_linear_scaling_200_to_800_and_400_to_1600():
    """
    SAT: no negative marking; Section A (raw 1/2 = 50% -> 500) + Section B (raw 2/2 = 100% -> 800)
    => Total Scaled = 1300 / 1600.
    """
    assert scale_sat_section(0.0, 10.0) == 200
    assert scale_sat_section(5.0, 10.0) == 500
    assert scale_sat_section(10.0, 10.0) == 800

    scheme = get_scheme("SAT")
    qa = {"id": "QA", "type": "mcq_classify", "section": "A"}
    qb = {"id": "QB", "type": "normal_form", "section": "B"}

    ra1 = apply_scheme_to_question(scheme, qa, GradeResult(1.0, 1.0, "correct", "ok"))
    ra2 = apply_scheme_to_question(scheme, qa, GradeResult(0.0, 1.0, "incorrect", "wrong"))
    rb1 = apply_scheme_to_question(scheme, qb, GradeResult(1.0, 1.0, "correct", "ok"))
    rb2 = apply_scheme_to_question(scheme, qb, GradeResult(1.0, 1.0, "correct", "ok"))

    assert ra2.marks_awarded == 0.0  # No negative marking

    agg = compute_exam_score(
        scheme,
        [
            {"question": qa, "result": ra1},
            {"question": qa, "result": ra2},
            {"question": qb, "result": rb1},
            {"question": qb, "result": rb2},
        ],
    )
    assert agg["sat_scaled"]["section_a_scaled"] == 500
    assert agg["sat_scaled"]["section_b_scaled"] == 800
    assert agg["sat_scaled"]["total_scaled"] == 1300


def test_board_scheme_stepwise_partial_credit():
    """
    BOARD: preserves step-wise partial credit without negative marking.
    """
    scheme = get_scheme("BOARD")
    q_nf = {"id": "Q1", "type": "normal_form", "section": "B"}
    q_eq = {"id": "Q2", "type": "equivalence", "section": "A"}

    r_nf = apply_scheme_to_question(scheme, q_nf, GradeResult(2.0, 4.0, "partial", "50%"))
    r_eq = apply_scheme_to_question(scheme, q_eq, GradeResult(0.0, 2.0, "incorrect", "wrong"))

    assert r_nf.marks_awarded == 2.0
    assert r_eq.marks_awarded == 0.0


def test_custom_teacher_scheme():
    """
    CUSTOM: teacher specifies +5/-2 for proof and +3/-0.5 for mcq_classify.
    """
    scheme = get_scheme(
        "CUSTOM",
        {
            "default_marks": 2.0,
            "marks_per_type": {"proof": 5.0, "mcq_classify": 3.0},
            "negative_per_type": {"proof": 2.0, "mcq_classify": 0.5},
            "allow_partial": True,
        },
    )
    assert scheme.get_max_marks("proof") == 5.0
    assert scheme.get_max_marks("mcq_classify") == 3.0

    q_proof = {"id": "QP", "type": "proof"}
    q_mcq = {"id": "QM", "type": "mcq_classify"}

    r_p = apply_scheme_to_question(scheme, q_proof, GradeResult(2.5, 5.0, "partial", "partial proof"))
    r_m = apply_scheme_to_question(scheme, q_mcq, GradeResult(0.0, 3.0, "incorrect", "wrong"))
    assert r_p.marks_awarded == 2.5
    assert r_m.marks_awarded == -0.5
