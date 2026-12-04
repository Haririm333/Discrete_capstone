"""
satisfiability.py - SAT Solver and Propositional Expression Classifier.

Provides:
- classify(expr): returns "Tautology", "Contradiction", or "Satisfiable (contingency)"
- find_assignment(expr): finds a single satisfying truth assignment (dict or None)
- find_all_assignments(expr): finds all satisfying truth assignments (models)
- dpll_solve(cnf_clauses): classic Davis-Putnam-Logemann-Loveland (DPLL) SAT solver
"""

import itertools
from typing import Dict, List, Optional, Set

from expr_parser import Node
from normal_forms import get_clauses, to_cnf
from truth_table import evaluate, get_variables


def classify(expr: Node) -> str:
    """
    Classify a propositional logic expression as:
      - "Tautology" (True under every assignment)
      - "Contradiction" (False under every assignment)
      - "Satisfiable (contingency)" (True under at least one assignment, but not all)
    """
    variables = get_variables(expr)

    if not variables:
        val = evaluate(expr, {})
        return "Tautology" if val else "Contradiction"

    has_true = False
    has_false = False

    for truth_values in itertools.product([True, False], repeat=len(variables)):
        assignment = dict(zip(variables, truth_values))
        val = evaluate(expr, assignment)
        if val:
            has_true = True
        else:
            has_false = True

        if has_true and has_false:
            return "Satisfiable (contingency)"

    if has_true and not has_false:
        return "Tautology"
    return "Contradiction"


def find_assignment(expr: Node) -> Optional[Dict[str, bool]]:
    """
    Find a satisfying truth assignment for the expression.
    Returns:
        dict mapping variable names to True/False, or None if unsatisfiable.
    """
    variables = get_variables(expr)

    if not variables:
        return {} if evaluate(expr, {}) else None

    for truth_values in itertools.product([True, False], repeat=len(variables)):
        assignment = dict(zip(variables, truth_values))
        if evaluate(expr, assignment):
            return assignment

    return None


def find_all_assignments(expr: Node) -> List[Dict[str, bool]]:
    """
    Find all satisfying truth assignments (models) for the expression.
    Returns:
        List of dicts mapping variable names to True/False.
    """
    variables = get_variables(expr)
    models: List[Dict[str, bool]] = []

    if not variables:
        if evaluate(expr, {}):
            models.append({})
        return models

    for truth_values in itertools.product([True, False], repeat=len(variables)):
        assignment = dict(zip(variables, truth_values))
        if evaluate(expr, assignment):
            models.append(assignment)

    return models


# ==========================================
# DPLL Algorithm (Unit Propagation + Pure Literal Elimination)
# ==========================================

def dpll_solve(expr: Node) -> Optional[Dict[str, bool]]:
    """
    Solve SAT using the classic DPLL algorithm on CNF clauses.
    Returns a satisfying assignment dictionary or None.
    """
    cnf_node = to_cnf(expr)
    raw_clauses = get_clauses(cnf_node, "CNF")

    # If CNF is trivially True
    if not raw_clauses or raw_clauses == [["T"]]:
        return {v: True for v in get_variables(expr)}
    # If CNF is trivially False
    if raw_clauses == [["F"]]:
        return None

    # Represent clauses as sets of literals (e.g. {'p', '~q'})
    clauses = [set(c) for c in raw_clauses]
    all_vars = get_variables(expr)

    def dpll_recursive(clauses_list: List[Set[str]], current_model: Dict[str, bool]) -> Optional[Dict[str, bool]]:
        # 1. Base cases
        # If all clauses satisfied (list is empty)
        if not clauses_list:
            # Fill unassigned variables with default False
            full_model = dict(current_model)
            for v in all_vars:
                if v not in full_model:
                    full_model[v] = True
            return full_model

        # If any clause is empty, contradiction
        if any(len(c) == 0 for c in clauses_list):
            return None

        # 2. Unit Propagation: find clauses of length 1
        unit_clauses = [c for c in clauses_list if len(c) == 1]
        if unit_clauses:
            unit_lit = next(iter(unit_clauses[0]))
            is_neg = unit_lit.startswith("~")
            var_name = unit_lit[1:] if is_neg else unit_lit
            var_val = not is_neg

            new_model = dict(current_model)
            new_model[var_name] = var_val

            # Simplify clauses with unit literal
            new_clauses = []
            opp_lit = var_name if is_neg else f"~{var_name}"
            for c in clauses_list:
                if unit_lit in c:
                    continue  # clause is satisfied
                new_c = c - {opp_lit}
                new_clauses.append(new_c)

            return dpll_recursive(new_clauses, new_model)

        # 3. Pure Literal Elimination
        all_lits: Set[str] = set().union(*clauses_list)
        for lit in all_lits:
            is_neg = lit.startswith("~")
            var_name = lit[1:] if is_neg else lit
            opp_lit = var_name if is_neg else f"~{var_name}"
            if opp_lit not in all_lits:
                new_model = dict(current_model)
                new_model[var_name] = not is_neg
                new_clauses = [c for c in clauses_list if lit not in c]
                return dpll_recursive(new_clauses, new_model)

        # 4. Branching heuristic: pick first unassigned variable
        chosen_var = None
        for c in clauses_list:
            for lit in c:
                v = lit[1:] if lit.startswith("~") else lit
                if v not in current_model:
                    chosen_var = v
                    break
            if chosen_var:
                break

        if not chosen_var:
            return current_model

        # Branch True
        model_true = dict(current_model)
        model_true[chosen_var] = True
        clauses_true = []
        for c in clauses_list:
            if chosen_var in c:
                continue
            clauses_true.append(c - {f"~{chosen_var}"})
        res = dpll_recursive(clauses_true, model_true)
        if res is not None:
            return res

        # Branch False
        model_false = dict(current_model)
        model_false[chosen_var] = False
        clauses_false = []
        for c in clauses_list:
            if f"~{chosen_var}" in c:
                continue
            clauses_false.append(c - {chosen_var})
        return dpll_recursive(clauses_false, model_false)

    return dpll_recursive(clauses, {})
