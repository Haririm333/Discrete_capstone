"""
normal_forms.py - Conversion of Propositional Logic expressions to CNF and DNF.

Provides:
- to_nnf(expr): Converts to Negation Normal Form
- to_cnf(expr): Converts to Conjunctive Normal Form (AND of OR clauses)
- to_dnf(expr): Converts to Disjunctive Normal Form (OR of AND terms)
- get_clauses(expr, form_type="CNF"): Extracts clause sets
- print_clause_form(expr, form_type="CNF"): Displays clauses and verifies equivalence
- verify_equivalence(expr1, expr2): Proves logical equivalence via truth table
"""

import itertools
from typing import List, Optional, Set, Tuple

from expr_parser import And, Const, Iff, Implies, Node, Not, Or, Var
from simplifier import apply_demorgan, eliminate_iff, eliminate_implications, remove_double_negation
from truth_table import evaluate, get_variables


def to_nnf(expr: Node) -> Node:
    """
    Convert an expression to Negation Normal Form (NNF) where negations
    only apply directly to atomic propositional variables.
    """
    # 1. Eliminate biconditionals
    e1 = eliminate_iff(expr)
    # 2. Eliminate implications
    e2 = eliminate_implications(e1)
    # 3. Repeatedly push NOTs down using De Morgan and remove double negations
    current = e2
    for _ in range(15):
        next_e = remove_double_negation(apply_demorgan(current))
        if next_e == current:
            break
        current = next_e
    return current


def _distribute_or_over_and(left: Node, right: Node) -> Node:
    """Distribute OR over AND: A | (B & C) => (A | B) & (A | C)."""
    if isinstance(left, And):
        # (L1 & L2) | R => (L1 | R) & (L2 | R)
        return And(_distribute_or_over_and(left.left, right),
                   _distribute_or_over_and(left.right, right))
    if isinstance(right, And):
        # L | (R1 & R2) => (L | R1) & (L | R2)
        return And(_distribute_or_over_and(left, right.left),
                   _distribute_or_over_and(left, right.right))
    return Or(left, right)


def _to_raw_cnf(expr: Node) -> Node:
    """Recursively convert NNF expression to raw CNF tree."""
    if isinstance(expr, (Var, Const)):
        return expr
    if isinstance(expr, Not):
        return expr
    if isinstance(expr, And):
        return And(_to_raw_cnf(expr.left), _to_raw_cnf(expr.right))
    if isinstance(expr, Or):
        left_cnf = _to_raw_cnf(expr.left)
        right_cnf = _to_raw_cnf(expr.right)
        return _distribute_or_over_and(left_cnf, right_cnf)
    raise TypeError(f"Unexpected node type in raw CNF conversion: {type(expr)}")


def _distribute_and_over_or(left: Node, right: Node) -> Node:
    """Distribute AND over OR: A & (B | C) => (A & B) | (A & C)."""
    if isinstance(left, Or):
        # (L1 | L2) & R => (L1 & R) | (L2 & R)
        return Or(_distribute_and_over_or(left.left, right),
                  _distribute_and_over_or(left.right, right))
    if isinstance(right, Or):
        # L & (R1 | R2) => (L & R1) | (L & R2)
        return Or(_distribute_and_over_or(left, right.left),
                  _distribute_and_over_or(left, right.right))
    return And(left, right)


def _to_raw_dnf(expr: Node) -> Node:
    """Recursively convert NNF expression to raw DNF tree."""
    if isinstance(expr, (Var, Const)):
        return expr
    if isinstance(expr, Not):
        return expr
    if isinstance(expr, Or):
        return Or(_to_raw_dnf(expr.left), _to_raw_dnf(expr.right))
    if isinstance(expr, And):
        left_dnf = _to_raw_dnf(expr.left)
        right_dnf = _to_raw_dnf(expr.right)
        return _distribute_and_over_or(left_dnf, right_dnf)
    raise TypeError(f"Unexpected node type in raw DNF conversion: {type(expr)}")


# ==========================================
# Clause Extraction & Simplification Helpers
# ==========================================

def _flatten_or(expr: Node) -> List[Node]:
    """Collect all disjuncts in an OR tree."""
    if isinstance(expr, Or):
        return _flatten_or(expr.left) + _flatten_or(expr.right)
    return [expr]


def _flatten_and(expr: Node) -> List[Node]:
    """Collect all conjuncts in an AND tree."""
    if isinstance(expr, And):
        return _flatten_and(expr.left) + _flatten_and(expr.right)
    return [expr]


def _build_or_tree(literals: List[Node]) -> Node:
    """Build a balanced or left-folded OR tree from literals."""
    if not literals:
        return Const(False)
    res = literals[0]
    for lit in literals[1:]:
        res = Or(res, lit)
    return res


def _build_and_tree(clauses: List[Node]) -> Node:
    """Build a balanced or left-folded AND tree from clauses."""
    if not clauses:
        return Const(True)
    res = clauses[0]
    for clause in clauses[1:]:
        res = And(res, clause)
    return res


def to_cnf(expr: Node) -> Node:
    """
    Convert expression to Conjunctive Normal Form (CNF), with clause simplification:
    - Removes duplicate literals in clauses: (p | p) => p
    - Eliminates trivial tautological clauses: (p | ~p) => True
    - Removes duplicate clauses: (p | q) & (p | q) => (p | q)
    """
    nnf = to_nnf(expr)
    raw_cnf = _to_raw_cnf(nnf)

    # Flatten into clauses
    raw_clauses = _flatten_and(raw_cnf)
    simplified_clauses: List[Node] = []
    seen_clauses: Set[Tuple[str, ...]] = set()

    for raw_clause in raw_clauses:
        literals = _flatten_or(raw_clause)

        # Remove duplicate literals while preserving order
        unique_lits: List[Node] = []
        lit_strs: Set[str] = set()
        has_tautology = False

        for lit in literals:
            lit_str = str(lit)
            if lit_str not in lit_strs:
                lit_strs.add(lit_str)
                unique_lits.append(lit)

            # Check if both p and ~p exist in this OR-clause
            if isinstance(lit, Not) and str(lit.operand) in lit_strs:
                has_tautology = True
            elif not isinstance(lit, Not) and f"~{lit_str}" in lit_strs:
                has_tautology = True

        # In CNF, a clause (L1 | L2 | ... | T) is True and can be dropped from the AND
        if has_tautology:
            continue

        # Sort literals canonically for deduplicating clauses
        sorted_lit_keys = tuple(sorted(str(l) for l in unique_lits))
        if sorted_lit_keys not in seen_clauses:
            seen_clauses.add(sorted_lit_keys)
            simplified_clauses.append(_build_or_tree(unique_lits))

    if not simplified_clauses:
        # If all clauses were tautologies, the entire CNF is True
        return Const(True)

    return _build_and_tree(simplified_clauses)


def to_dnf(expr: Node) -> Node:
    """
    Convert expression to Disjunctive Normal Form (DNF), with term simplification:
    - Removes duplicate literals in terms: (p & p) => p
    - Eliminates contradictory terms: (p & ~p) => False
    - Removes duplicate terms: (p & q) | (p & q) => (p & q)
    """
    nnf = to_nnf(expr)
    raw_dnf = _to_raw_dnf(nnf)

    # Flatten into terms
    raw_terms = _flatten_or(raw_dnf)
    simplified_terms: List[Node] = []
    seen_terms: Set[Tuple[str, ...]] = set()

    for raw_term in raw_terms:
        literals = _flatten_and(raw_term)

        unique_lits: List[Node] = []
        lit_strs: Set[str] = set()
        has_contradiction = False

        for lit in literals:
            lit_str = str(lit)
            if lit_str not in lit_strs:
                lit_strs.add(lit_str)
                unique_lits.append(lit)

            # Check if both p and ~p exist in this AND-term
            if isinstance(lit, Not) and str(lit.operand) in lit_strs:
                has_contradiction = True
            elif not isinstance(lit, Not) and f"~{lit_str}" in lit_strs:
                has_contradiction = True

        # In DNF, a term (L1 & L2 & ... & F) is False and can be dropped from the OR
        if has_contradiction:
            continue

        sorted_lit_keys = tuple(sorted(str(l) for l in unique_lits))
        if sorted_lit_keys not in seen_terms:
            seen_terms.add(sorted_lit_keys)
            simplified_terms.append(_build_and_tree(unique_lits))

    if not simplified_terms:
        # If all terms were contradictions, the entire DNF is False
        return Const(False)

    return _build_or_tree(simplified_terms)


def verify_equivalence(expr1: Node, expr2: Node) -> bool:
    """
    Verify if two expressions are logically equivalent by comparing
    their truth tables on all combined variable assignments.
    """
    vars1 = set(get_variables(expr1))
    vars2 = set(get_variables(expr2))
    all_vars = sorted(list(vars1 | vars2))

    # Test all 2^n assignments
    for truth_values in itertools.product([True, False], repeat=len(all_vars)):
        assignment = dict(zip(all_vars, truth_values))
        if evaluate(expr1, assignment) != evaluate(expr2, assignment):
            return False
    return True


def get_clauses(expr: Node, form_type: str = "CNF") -> List[List[str]]:
    """
    Extract clause list representation:
      CNF: list of OR-clauses, where each clause is a list of literal strings
      DNF: list of AND-terms, where each term is a list of literal strings
    """
    if form_type.upper() == "CNF":
        cnf_node = to_cnf(expr) if not isinstance(expr, (And, Or, Var, Not, Const)) else expr
        clauses = _flatten_and(cnf_node)
        result = []
        for c in clauses:
            lits = [str(l) for l in _flatten_or(c)]
            result.append(lits)
        return result
    else:
        dnf_node = to_dnf(expr) if not isinstance(expr, (And, Or, Var, Not, Const)) else expr
        terms = _flatten_or(dnf_node)
        result = []
        for t in terms:
            lits = [str(l) for l in _flatten_and(t)]
            result.append(lits)
        return result


def print_clause_form(expr: Node, form_type: str = "CNF") -> str:
    """
    Print expression in CNF or DNF along with clause set notation
    and verification of logical equivalence against original expression.
    """
    form_type = form_type.upper()
    if form_type == "CNF":
        normal_expr = to_cnf(expr)
        clauses = get_clauses(normal_expr, "CNF")
        name = "Conjunctive Normal Form (CNF)"
        set_repr = "{ " + ", ".join("{" + ", ".join(c) + "}" for c in clauses) + " }"
    else:
        normal_expr = to_dnf(expr)
        clauses = get_clauses(normal_expr, "DNF")
        name = "Disjunctive Normal Form (DNF)"
        set_repr = "{ " + ", ".join("{" + ", ".join(t) + "}" for t in clauses) + " }"

    is_equiv = verify_equivalence(expr, normal_expr)
    status_str = "Verified equivalent (truth table comparison passed)" if is_equiv else "WARNING: Verification failed"

    output = (
        f"--- {name} ---\n"
        f"Expression : {normal_expr}\n"
        f"Clause Set : {set_repr}\n"
        f"Status     : {status_str}"
    )
    print(output)
    return output
