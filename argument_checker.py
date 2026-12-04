"""
argument_checker.py - Propositional Argument Validity Checker and Inference Engine.

Provides:
- is_valid(premises, conclusion): Truth-table based validity checking.
  Identifies critical rows and reports counterexamples if invalid.
- apply_rules(premises, conclusion): Forward-chaining natural deduction engine
  using classic inference rules:
    * Modus Ponens (MP)
    * Modus Tollens (MT)
    * Hypothetical Syllogism (HS)
    * Disjunctive Syllogism (DS)
    * Simplification (Simp)
    * Conjunction (Conj)
    * Double Negation Elimination (DN)
"""

import itertools
from typing import Any, Dict, List, Optional, Set, Tuple

from expr_parser import And, Implies, Node, Not, Or, Var
from simplifier import remove_double_negation
from truth_table import evaluate, format_bool, get_variables


def is_valid(premises: List[Node], conclusion: Node) -> Dict[str, Any]:
    """
    Check whether an argument is valid using the truth table method.
    An argument is valid if and only if in every row where all premises are True,
    the conclusion is also True (a tautological implication: P1 & P2 & ... & Pn -> C).

    Returns:
        dict containing:
          - 'is_valid': bool
          - 'counterexample': Dict[str, bool] or None
          - 'critical_rows': list of assignments where all premises are True
          - 'all_variables': list of all variable names
          - 'rows_data': full table evaluation rows
          - 'error': error message if variable limit (>10) exceeded
    """
    all_vars_set: Set[str] = set(get_variables(conclusion))
    for p in premises:
        all_vars_set |= set(get_variables(p))
    all_vars = sorted(list(all_vars_set))

    if len(all_vars) > 10:
        return {
            "error": f"Argument involves {len(all_vars)} variables. Maximum supported is 10.",
            "is_valid": False,
            "counterexample": None,
            "critical_rows": [],
            "all_variables": all_vars,
            "rows_data": []
        }

    critical_rows: List[Dict[str, Any]] = []
    counterexample: Optional[Dict[str, bool]] = None
    rows_data: List[Dict[str, Any]] = []

    for truth_values in itertools.product([True, False], repeat=len(all_vars)):
        assignment = dict(zip(all_vars, truth_values))
        premise_vals = [evaluate(p, assignment) for p in premises]
        all_premises_true = all(premise_vals) if premise_vals else True
        concl_val = evaluate(conclusion, assignment)

        row_info = {
            "assignment": assignment,
            "premise_vals": premise_vals,
            "all_premises_true": all_premises_true,
            "conclusion_val": concl_val
        }
        rows_data.append(row_info)

        if all_premises_true:
            critical_rows.append(row_info)
            if not concl_val and counterexample is None:
                counterexample = assignment

    valid = (counterexample is None)
    return {
        "is_valid": valid,
        "counterexample": counterexample,
        "critical_rows": critical_rows,
        "all_variables": all_vars,
        "rows_data": rows_data,
        "error": None
    }


# ==========================================
# Rules of Inference Helpers
# ==========================================

def _is_negation_of(a: Node, b: Node) -> bool:
    """Return True if a is logically the negation of b (or vice-versa)."""
    if isinstance(a, Not) and a.operand == b:
        return True
    if isinstance(b, Not) and b.operand == a:
        return True
    return remove_double_negation(Not(a)) == remove_double_negation(b)


def _make_negation(a: Node) -> Node:
    """Construct the simplified negation of a formula."""
    if isinstance(a, Not):
        return a.operand
    return Not(a)


class DeductionStep:
    """Represents a single step in a formal proof."""
    def __init__(self, step_num: int, formula: Node, rule_name: str, cited_lines: List[int]):
        self.step_num = step_num
        self.formula = formula
        self.rule_name = rule_name
        self.cited_lines = cited_lines

    def __str__(self) -> str:
        lines_str = ", ".join(f"({n})" for n in self.cited_lines)
        if self.rule_name == "Premise":
            return f"Step {self.step_num}: {self.formula} [Premise]"
        return f"Step {self.step_num}: {self.formula} [By {self.rule_name} on {lines_str}]"


def apply_rules(premises: List[Node], conclusion: Node) -> Tuple[bool, List[DeductionStep]]:
    """
    Attempt to construct a formal step-by-step proof using standard rules of inference:
      1. Modus Ponens (MP): P -> Q, P  =>  Q
      2. Modus Tollens (MT): P -> Q, ~Q  =>  ~P
      3. Hypothetical Syllogism (HS): P -> Q, Q -> R  =>  P -> R
      4. Disjunctive Syllogism (DS): P | Q, ~P  =>  Q
      5. Simplification (Simp): P & Q  =>  P, Q
      6. Conjunction (Conj): P, Q  =>  P & Q
      7. Double Negation (DN): ~~P  =>  P

    Returns:
        (proof_found: bool, steps: List[DeductionStep])
    """
    steps: List[DeductionStep] = []
    # Map formula string to step number for quick lookup
    known_formulas: Dict[str, int] = {}
    known_nodes: List[Node] = []

    # 1. Initialize with premises
    for i, p in enumerate(premises, 1):
        step = DeductionStep(len(steps) + 1, p, "Premise", [])
        steps.append(step)
        p_str = str(p)
        if p_str not in known_formulas:
            known_formulas[p_str] = step.step_num
            known_nodes.append(p)

    target_str = str(conclusion)

    # Check if conclusion is already among premises
    if target_str in known_formulas:
        return True, steps

    # Forward chaining search loop
    max_steps = 40
    changed = True

    while changed and len(steps) < max_steps:
        changed = False
        new_inferences: List[Tuple[Node, str, List[int]]] = []

        # Try 1-premise rules: Simplification & Double Negation
        for node in known_nodes:
            idx = known_formulas[str(node)]

            # Simplification: P & Q => P, Q
            if isinstance(node, And):
                for part in (node.left, node.right):
                    if str(part) not in known_formulas:
                        new_inferences.append((part, "Simplification", [idx]))

            # Double Negation: ~~P => P
            if isinstance(node, Not) and isinstance(node.operand, Not):
                inner = node.operand.operand
                if str(inner) not in known_formulas:
                    new_inferences.append((inner, "Double Negation", [idx]))

        # Try 2-premise rules: MP, MT, HS, DS
        n = len(known_nodes)
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                node1 = known_nodes[i]
                node2 = known_nodes[j]
                idx1 = known_formulas[str(node1)]
                idx2 = known_formulas[str(node2)]

                # Modus Ponens: node1 is (P -> Q) and node2 is P => Q
                if isinstance(node1, Implies):
                    if node1.left == node2 or str(node1.left) == str(node2):
                        if str(node1.right) not in known_formulas:
                            new_inferences.append((node1.right, "Modus Ponens", [idx1, idx2]))

                    # Modus Tollens: node1 is (P -> Q) and node2 is ~Q => ~P
                    if _is_negation_of(node2, node1.right):
                        neg_p = _make_negation(node1.left)
                        if str(neg_p) not in known_formulas:
                            new_inferences.append((neg_p, "Modus Tollens", [idx1, idx2]))

                    # Hypothetical Syllogism: node1 is (P -> Q) and node2 is (Q -> R) => P -> R
                    if isinstance(node2, Implies):
                        if node1.right == node2.left or str(node1.right) == str(node2.left):
                            new_imp = Implies(node1.left, node2.right)
                            if str(new_imp) not in known_formulas:
                                new_inferences.append((new_imp, "Hypothetical Syllogism", [idx1, idx2]))

                # Disjunctive Syllogism: node1 is (P | Q) and node2 is ~P => Q (or ~Q => P)
                if isinstance(node1, Or):
                    if _is_negation_of(node2, node1.left):
                        if str(node1.right) not in known_formulas:
                            new_inferences.append((node1.right, "Disjunctive Syllogism", [idx1, idx2]))
                    if _is_negation_of(node2, node1.right):
                        if str(node1.left) not in known_formulas:
                            new_inferences.append((node1.left, "Disjunctive Syllogism", [idx1, idx2]))

        # Check Conjunction if conclusion is And
        if isinstance(conclusion, And):
            c_left_str = str(conclusion.left)
            c_right_str = str(conclusion.right)
            if c_left_str in known_formulas and c_right_str in known_formulas:
                idx_l = known_formulas[c_left_str]
                idx_r = known_formulas[c_right_str]
                if target_str not in known_formulas:
                    new_inferences.append((conclusion, "Conjunction", [idx_l, idx_r]))

        # Apply new inferences
        for formula, rule_name, cited_lines in new_inferences:
            f_str = str(formula)
            if f_str not in known_formulas:
                changed = True
                step = DeductionStep(len(steps) + 1, formula, rule_name, cited_lines)
                steps.append(step)
                known_formulas[f_str] = step.step_num
                known_nodes.append(formula)

                if f_str == target_str:
                    return True, steps

    # Proof search completed
    proof_found = target_str in known_formulas
    return proof_found, steps
