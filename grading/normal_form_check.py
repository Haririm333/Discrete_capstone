"""
grading/normal_form_check.py - Structural CNF and DNF AST checkers.

Provides structural verification separate from semantic equivalence so
normal_form questions can award 50% for structural form and 50% for equivalence.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import And, Const, Node, Not, Or, Var


def is_literal(node: Node) -> bool:
    """
    Return True if node is an atomic literal:
      - Var (e.g., p)
      - Const (True / False)
      - Not(Var) or Not(Const) (e.g., ~p)
    Double negations (~~p) and negated compound expressions (~(p & q)) are NOT literals.
    """
    if isinstance(node, (Var, Const)):
        return True
    if isinstance(node, Not) and isinstance(node.operand, (Var, Const)):
        return True
    return False


def is_cnf_clause(node: Node) -> bool:
    """Return True if node is a disjunction (OR tree) of literals."""
    if is_literal(node):
        return True
    if isinstance(node, Or):
        return is_cnf_clause(node.left) and is_cnf_clause(node.right)
    return False


def is_cnf(node: Node) -> bool:
    """
    Return True if node is structurally in Conjunctive Normal Form (CNF):
    a conjunction (AND tree) of one or more OR-clauses of literals.
    """
    if is_cnf_clause(node):
        return True
    if isinstance(node, And):
        return is_cnf(node.left) and is_cnf(node.right)
    return False


def is_dnf_term(node: Node) -> bool:
    """Return True if node is a conjunction (AND tree) of literals."""
    if is_literal(node):
        return True
    if isinstance(node, And):
        return is_dnf_term(node.left) and is_dnf_term(node.right)
    return False


def is_dnf(node: Node) -> bool:
    """
    Return True if node is structurally in Disjunctive Normal Form (DNF):
    a disjunction (OR tree) of one or more AND-terms of literals.
    """
    if is_dnf_term(node):
        return True
    if isinstance(node, Or):
        return is_dnf(node.left) and is_dnf(node.right)
    return False
