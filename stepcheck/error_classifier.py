"""
stepcheck/error_classifier.py - Mistake Classifier for Invalid Propositional Logic Steps.

Given an invalid transition (before -> after), compares `after` against known faulty
AST transformations of `before` (and its subtrees) to diagnose the exact mistake
and provide a one-line correction.
"""

import os
import sys
from typing import Callable, Dict, List, Optional, Tuple

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import And, Iff, Implies, Node, Not, Or
from simplifier import remove_double_negation, simplify
from truth_table import get_variables

from stepcheck.rewrite_rules import RULE_REGISTRY, iter_single_step_rewrites


def _fault_demorgan_not_flipped(node: Node) -> List[Tuple[Node, Node, str]]:
    """Negation not flipped/distributed properly in De Morgan."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, Not):
        inner = node.operand
        if isinstance(inner, And):
            intended = Or(Not(inner.left), Not(inner.right))
            # Variants where one or both negations were missed
            for bad in (
                Or(inner.left, inner.right),
                Or(Not(inner.left), inner.right),
                Or(inner.left, Not(inner.right)),
            ):
                out.append((bad, intended, "Negation not flipped to all terms in De Morgan's Law"))
            # Case ~(~p & q) written as ~p | ~q instead of ~~p | ~q
            if isinstance(inner.left, Not):
                out.append((
                    Or(inner.left, Not(inner.right)),
                    remove_double_negation(intended),
                    "Negation not flipped on negated term in De Morgan's Law",
                ))
            if isinstance(inner.right, Not):
                out.append((
                    Or(Not(inner.left), inner.right),
                    remove_double_negation(intended),
                    "Negation not flipped on negated term in De Morgan's Law",
                ))
        elif isinstance(inner, Or):
            intended = And(Not(inner.left), Not(inner.right))
            for bad in (
                And(inner.left, inner.right),
                And(Not(inner.left), inner.right),
                And(inner.left, Not(inner.right)),
            ):
                out.append((bad, intended, "Negation not flipped to all terms in De Morgan's Law"))
    return out


def _fault_demorgan_op_not_swapped(node: Node) -> List[Tuple[Node, Node, str]]:
    """AND/OR connective not swapped during De Morgan's Law."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, Not):
        inner = node.operand
        if isinstance(inner, And):
            intended = Or(Not(inner.left), Not(inner.right))
            out.append((And(Not(inner.left), Not(inner.right)), intended, "AND not swapped to OR in De Morgan's Law"))
            if isinstance(inner.left, Not) or isinstance(inner.right, Not):
                out.append((
                    remove_double_negation(And(Not(inner.left), Not(inner.right))),
                    remove_double_negation(intended),
                    "AND not swapped to OR in De Morgan's Law",
                ))
        elif isinstance(inner, Or):
            intended = And(Not(inner.left), Not(inner.right))
            out.append((Or(Not(inner.left), Not(inner.right)), intended, "OR not swapped to AND in De Morgan's Law"))
            if isinstance(inner.left, Not) or isinstance(inner.right, Not):
                out.append((
                    remove_double_negation(Or(Not(inner.left), Not(inner.right))),
                    remove_double_negation(intended),
                    "OR not swapped to AND in De Morgan's Law",
                ))
    return out


def _fault_converse_implication(node: Node) -> List[Tuple[Node, Node, str]]:
    """Converse (B -> A or ~B | A) used instead of A -> B (~A | B)."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, Implies):
        intended = Or(Not(node.left), node.right)
        out.append((Implies(node.right, node.left), node, "Converse (B -> A) used in place of implication (A -> B)"))
        out.append((Or(Not(node.right), node.left), intended, "Converse (~B | A) used instead of implication elimination (~A | B)"))
    return out


def _fault_inverse_implication(node: Node) -> List[Tuple[Node, Node, str]]:
    """Inverse (~A -> ~B or A | ~B) used instead of A -> B (~A | B)."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, Implies):
        intended = Or(Not(node.left), node.right)
        out.append((Implies(Not(node.left), Not(node.right)), Implies(Not(node.right), Not(node.left)), "Inverse (~A -> ~B) used instead of contrapositive (~B -> ~A)"))
        out.append((Or(node.left, Not(node.right)), intended, "Inverse/flipped negation (A | ~B) used instead of (~A | B)"))
    return out


def _fault_dropped_negation(node: Node) -> List[Tuple[Node, Node, str]]:
    """Negation dropped (~X -> X or ~~X -> ~X)."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, Not):
        if isinstance(node.operand, Not):
            out.append((node, node.operand.operand, "Single negation kept instead of double negation elimination"))
        else:
            out.append((node.operand, node, "Dropped negation (~)"))
    return out


def _fault_wrong_distribution(node: Node) -> List[Tuple[Node, Node, str]]:
    """Incorrect distributive expansion."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, And) and isinstance(node.right, Or):
        a, b, c = node.left, node.right.left, node.right.right
        intended = Or(And(a, b), And(a, c))
        for bad in (
            And(And(a, b), And(a, c)),
            And(Or(a, b), Or(a, c)),
            Or(And(a, b), c),
            Or(a, And(b, c)),
        ):
            out.append((bad, intended, "Wrong distribution of AND over OR"))
    if isinstance(node, Or) and isinstance(node.right, And):
        a, b, c = node.left, node.right.left, node.right.right
        intended = And(Or(a, b), Or(a, c))
        for bad in (
            Or(Or(a, b), Or(a, c)),
            Or(And(a, b), And(a, c)),
            And(Or(a, b), c),
            And(a, Or(b, c)),
        ):
            out.append((bad, intended, "Wrong distribution of OR over AND"))
    return out


def _fault_biconditional_sign(node: Node) -> List[Tuple[Node, Node, str]]:
    """Sign or operator error on biconditional elimination."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, Iff):
        a, b = node.left, node.right
        intended_imp = And(Implies(a, b), Implies(b, a))
        intended_dnf = Or(And(a, b), And(Not(a), Not(b)))
        for bad in (
            Or(Implies(a, b), Implies(b, a)),
            And(Implies(a, b), Implies(Not(b), Not(a))),
            Or(And(a, b), And(a, Not(b))),
            Or(And(a, b), And(Not(a), b)),
            And(And(a, b), And(Not(a), Not(b))),
            Or(And(a, Not(b)), And(Not(a), b)),
        ):
            intended = intended_imp if isinstance(bad.left, Implies) else intended_dnf
            out.append((bad, intended, "Sign or connective error on biconditional elimination"))
    return out


def _fault_dropped_literal_or_clause(node: Node) -> List[Tuple[Node, Node, str]]:
    """Dropped a literal or sub-clause from AND/OR."""
    out: List[Tuple[Node, Node, str]] = []
    if isinstance(node, (And, Or)):
        out.append((node.left, node, "Dropped right literal or clause"))
        out.append((node.right, node, "Dropped left literal or clause"))
    return out


_FAULT_GENERATORS: List[Tuple[str, Callable[[Node], List[Tuple[Node, Node, str]]]]] = [
    ("demorgan_op_not_swapped", _fault_demorgan_op_not_swapped),
    ("demorgan_not_flipped", _fault_demorgan_not_flipped),
    ("converse_as_implication", _fault_converse_implication),
    ("inverse_as_implication", _fault_inverse_implication),
    ("biconditional_sign_error", _fault_biconditional_sign),
    ("wrong_distribution", _fault_wrong_distribution),
    ("dropped_negation", _fault_dropped_negation),
    ("dropped_literal_or_clause", _fault_dropped_literal_or_clause),
]


def _iter_faults(node: Node, gen_fn):
    for bad_sub, good_sub, label in gen_fn(node):
        yield bad_sub, good_sub, label
    if isinstance(node, Not):
        for b, g, lbl in _iter_faults(node.operand, gen_fn):
            yield Not(b), Not(g), lbl
    elif isinstance(node, And):
        for b, g, lbl in _iter_faults(node.left, gen_fn):
            yield And(b, node.right), And(g, node.right), lbl
        for b, g, lbl in _iter_faults(node.right, gen_fn):
            yield And(node.left, b), And(node.left, g), lbl
    elif isinstance(node, Or):
        for b, g, lbl in _iter_faults(node.left, gen_fn):
            yield Or(b, node.right), Or(g, node.right), lbl
        for b, g, lbl in _iter_faults(node.right, gen_fn):
            yield Or(node.left, b), Or(node.left, g), lbl
    elif isinstance(node, Implies):
        for b, g, lbl in _iter_faults(node.left, gen_fn):
            yield Implies(b, node.right), Implies(g, node.right), lbl
        for b, g, lbl in _iter_faults(node.right, gen_fn):
            yield Implies(node.left, b), Implies(node.left, g), lbl
    elif isinstance(node, Iff):
        for b, g, lbl in _iter_faults(node.left, gen_fn):
            yield Iff(b, node.right), Iff(g, node.right), lbl
        for b, g, lbl in _iter_faults(node.right, gen_fn):
            yield Iff(node.left, b), Iff(node.left, g), lbl


def _best_suggested_rewrite(before: Node) -> str:
    """Produce a helpful 1-step valid rewrite or next simplification step."""
    steps = simplify(before)
    if steps and steps[0][1] != before:
        return str(steps[0][1])
    for _, rw_fn in RULE_REGISTRY:
        for cand, _ in iter_single_step_rewrites(before, rw_fn):
            if cand != before:
                return str(cand)
    return str(before)


def classify_step_error(before: Node, after: Node, cited_law: Optional[str] = None) -> Dict[str, str]:
    """
    Classify an INVALID step (before -> after) into a known propositional logic
    mistake category and return a plain-language label + one-line correction.
    """
    for code, gen_fn in _FAULT_GENERATORS:
        for bad_tree, good_tree, label in _iter_faults(before, gen_fn):
            if bad_tree == after:
                return {
                    "mistake_code": code,
                    "mistake_label": label,
                    "suggested_correction": str(good_tree),
                    "explanation": f"{label}. Correct line: {good_tree}",
                }

    # Fallback: check if variables were dropped compared to before
    vars_before = set(get_variables(before))
    vars_after = set(get_variables(after))
    if vars_after < vars_before:
        missing = sorted(vars_before - vars_after)
        sug = _best_suggested_rewrite(before)
        return {
            "mistake_code": "dropped_literal_or_clause",
            "mistake_label": f"Dropped literal/variable(s): {', '.join(missing)}",
            "suggested_correction": sug,
            "explanation": f"Variable(s) {', '.join(missing)} dropped without valid elimination. Suggested step: {sug}",
        }

    # Check if student appears to have tried a specific law
    sug = _best_suggested_rewrite(before)
    return {
        "mistake_code": "non_equivalent_transformation",
        "mistake_label": "Non-equivalent formula transformation",
        "suggested_correction": sug,
        "explanation": f"Formula '{after}' is not logically equivalent to '{before}'. Suggested valid step: {sug}",
    }
