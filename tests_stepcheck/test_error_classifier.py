"""
tests_stepcheck/test_error_classifier.py - Fault classification tests for INVALID steps.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import parse
from stepcheck.error_classifier import classify_step_error


def test_error_classifier_all_fault_categories():
    # 1. Negation not flipped in De Morgan
    e1 = classify_step_error(parse("~(p & q)"), parse("p | q"))
    assert e1["mistake_code"] == "demorgan_not_flipped"

    # 2. AND/OR not swapped in De Morgan
    e2 = classify_step_error(parse("~(p & q)"), parse("~p & ~q"))
    assert e2["mistake_code"] == "demorgan_op_not_swapped"

    # 3. Converse used as implication
    e3 = classify_step_error(parse("p -> q"), parse("q -> p"))
    assert e3["mistake_code"] == "converse_as_implication"

    # 4. Inverse used as implication
    e4 = classify_step_error(parse("p -> q"), parse("~p -> ~q"))
    assert e4["mistake_code"] == "inverse_as_implication"

    # 5. Dropped negation
    e5 = classify_step_error(parse("~p & q"), parse("p & q"))
    assert e5["mistake_code"] == "dropped_negation"

    # 6. Dropped literal or clause
    e6 = classify_step_error(parse("(p | q) & r"), parse("p | q"))
    assert e6["mistake_code"] == "dropped_literal_or_clause"

    # 7. Wrong distribution
    e7 = classify_step_error(parse("p & (q | r)"), parse("(p & q) & (p & r)"))
    assert e7["mistake_code"] == "wrong_distribution"

    # 8. Sign error on biconditional
    e8 = classify_step_error(parse("p <-> q"), parse("(p & q) | (p & ~q)"))
    assert e8["mistake_code"] == "biconditional_sign_error"
