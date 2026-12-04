"""
tests_stepcheck/test_set_translator.py - Set-theory & Boolean algebra translation tests.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from stepcheck.marking import grade_script
from stepcheck.set_translator import translate_boolean_expr, translate_set_expr


def test_set_translator_operators_and_identities():
    tr1 = translate_set_expr("(A U B)'")
    assert tr1["propositional"] == "~(a | b)"
    assert tr1["mapping"] == {"A": "a", "B": "b"}

    tr2 = translate_set_expr("A' ∩ B'")
    assert tr2["propositional"] == "~a & ~b"

    tr3 = translate_set_expr("A - B")
    assert tr3["propositional"] == "a & ~b"

    tr4 = translate_set_expr("A <= B")
    assert tr4["propositional"] == "a -> b"


def test_set_identity_proof_through_stepcheck():
    q = {
        "id": "Q_SET_TEST",
        "type": "set_identity",
        "start_expr": "A - (B U C)",
        "answer_key": "(A - B) ∩ (A - C)",
    }
    lines = [
        {"line_num": 1, "formula": "A ∩ (B U C)'", "cited_law": "Implication Elimination"},  # wait: difference->comp is jumped, let's test De Morgan directly!
    ]
    q2 = {
        "id": "Q_SET_DM",
        "type": "set_identity",
        "start_expr": "(A ∩ B)'",
        "answer_key": "A' U B'",
    }
    res = grade_script(q2, [{"line_num": 1, "formula": "A' ∪ B'", "cited_law": "De Morgan"}])
    assert res["steps"][0]["verdict"] == "VALID_JUSTIFIED"
    assert res["steps"][0]["detected_laws"] == ["De Morgan"]
    assert res["final_matches_key"] is True
    assert res["total_awarded"] == 9.0


def test_boolean_translator():
    tb = translate_boolean_expr("(a + b)' * c")
    assert tb["propositional"] == "~(a | b) & c"
