"""
tests_stepcheck/test_rewrite_rules.py - Bidirectional AST rewrite rule & law identification tests.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import parse
from stepcheck.rewrite_rules import compare_cited_law, identify_law


def _laws(before_str: str, after_str: str):
    return [m["law"] for m in identify_law(parse(before_str), parse(after_str))]


def test_all_14_laws_bidirectional_and_subtree():
    # 1. De Morgan (both directions + nested subtree)
    assert "De Morgan" in _laws("~(p & q)", "~p | ~q")
    assert "De Morgan" in _laws("~p | ~q", "~(p & q)")
    assert "De Morgan" in _laws("r & ~(p | q)", "r & (~p & ~q)")

    # 2. Double Negation
    assert "Double Negation" in _laws("~~p", "p")
    assert "Double Negation" in _laws("p", "~~p")

    # 3. Implication Elimination
    assert "Implication Elimination" in _laws("p -> q", "~p | q")
    assert "Implication Elimination" in _laws("~p | q", "p -> q")

    # 4. Biconditional Elimination
    assert "Biconditional Elimination" in _laws("p <-> q", "(p -> q) & (q -> p)")
    assert "Biconditional Elimination" in _laws("(p -> q) & (q -> p)", "p <-> q")
    assert "Biconditional Elimination" in _laws("p <-> q", "(p & q) | (~p & ~q)")

    # 5. Distributive (AND over OR, OR over AND, both directions)
    assert "Distributive" in _laws("p & (q | r)", "(p & q) | (p & r)")
    assert "Distributive" in _laws("(p & q) | (p & r)", "p & (q | r)")
    assert "Distributive" in _laws("p | (q & r)", "(p | q) & (p | r)")
    assert "Distributive" in _laws("(p | q) & (p | r)", "p | (q & r)")

    # 6. Associative
    assert "Associative" in _laws("(p & q) & r", "p & (q & r)")
    assert "Associative" in _laws("p | (q | r)", "(p | q) | r")

    # 7. Commutative
    assert "Commutative" in _laws("p & q", "q & p")
    assert "Commutative" in _laws("p | q", "q | p")
    assert "Commutative" in _laws("p <-> q", "q <-> p")

    # 8. Absorption
    assert "Absorption" in _laws("p | (p & q)", "p")
    assert "Absorption" in _laws("p & (p | q)", "p")

    # 9. Idempotent
    assert "Idempotent" in _laws("p & p", "p")
    assert "Idempotent" in _laws("p | p", "p")
    assert "Idempotent" in _laws("p", "p & p")

    # 10. Identity
    assert "Identity" in _laws("p & True", "p")
    assert "Identity" in _laws("p | False", "p")
    assert "Identity" in _laws("p", "p & True")

    # 11. Domination
    assert "Domination" in _laws("p | True", "True")
    assert "Domination" in _laws("p & False", "False")

    # 12. Complement
    assert "Complement" in _laws("p | ~p", "True")
    assert "Complement" in _laws("p & ~p", "False")

    # 13. Contrapositive
    assert "Contrapositive" in _laws("p -> q", "~q -> ~p")
    assert "Contrapositive" in _laws("~q -> ~p", "p -> q")

    # 14. Exportation
    assert "Exportation" in _laws("(p & q) -> r", "p -> (q -> r)")
    assert "Exportation" in _laws("p -> (q -> r)", "(p & q) -> r")


def test_compare_cited_law_mismatch_detection():
    ok = compare_cited_law("De Morgan's Law", ["De Morgan"])
    assert ok["mismatch"] is False

    bad = compare_cited_law("Distributive", ["De Morgan"])
    assert bad["mismatch"] is True
    assert "Distributive" in bad["note"]
