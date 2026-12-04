"""
grading/graders.py - Question graders for all 8 propositional logic question types.

All semantic grading uses the existing sat_logic_validator engine:
  - expr_parser (parse, ParseError, AST nodes)
  - truth_table (get_variables, evaluate, generate_table)
  - simplifier (simplify, remove_double_negation)
  - normal_forms (to_cnf, to_dnf, get_clauses, verify_equivalence)
  - satisfiability (classify, find_assignment, dpll_solve)
  - argument_checker (is_valid, apply_rules)
"""

import itertools
import os
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from argument_checker import _is_negation_of, _make_negation, apply_rules, is_valid
from expr_parser import And, Const, Iff, Implies, Node, Not, Or, Var
from normal_forms import get_clauses, to_cnf, to_dnf, verify_equivalence
from satisfiability import classify, dpll_solve, find_all_assignments, find_assignment
from simplifier import simplify
from truth_table import evaluate, format_bool, generate_table, get_variables

from grading.models import MAX_VARIABLES, GradeResult, check_variable_cap, safe_parse
from grading.normal_form_check import is_cnf, is_dnf


# =============================================================================
# Shared Utilities
# =============================================================================

def count_operators(node: Node) -> int:
    """Count total logical operators (Not, And, Or, Implies, Iff) in an AST."""
    if isinstance(node, (Var, Const)):
        return 0
    if isinstance(node, Not):
        return 1 + count_operators(node.operand)
    if isinstance(node, (And, Or, Implies, Iff)):
        return 1 + count_operators(node.left) + count_operators(node.right)
    return 0


def _find_distinguishing_assignment(expr_a: Node, expr_b: Node) -> Optional[Dict[str, bool]]:
    """Find an assignment where expr_a and expr_b evaluate to different truth values."""
    ok, all_vars, _ = check_variable_cap([expr_a, expr_b])
    if not ok:
        return None
    for tvs in itertools.product([True, False], repeat=len(all_vars)):
        asgn = dict(zip(all_vars, tvs))
        if evaluate(expr_a, asgn) != evaluate(expr_b, asgn):
            return asgn
    return None


def _format_asgn(asgn: Optional[Dict[str, bool]]) -> str:
    if not asgn:
        return "{}"
    parts = [f"{k}={'T' if v else 'F'}" for k, v in sorted(asgn.items())]
    return "{" + ", ".join(parts) + "}"


def _parse_bool_token(val: Any) -> Optional[bool]:
    """Convert 'T'/'F'/'True'/'False'/'1'/'0'/bool into bool or None."""
    if isinstance(val, bool):
        return val
    if val is None:
        return None
    s = str(val).strip().lower()
    if s in ("t", "true", "1"):
        return True
    if s in ("f", "false", "0"):
        return False
    return None


def _parse_assignment_input(raw: Any) -> Tuple[Optional[Dict[str, bool]], Optional[str]]:
    """
    Parse a student truth assignment provided as a dict or string like 'p=T, q=F'.
    Returns (assignment_dict, error_message).
    """
    if raw is None:
        return None, "No assignment provided."

    if isinstance(raw, dict):
        if not raw:
            return None, "Empty assignment provided."
        parsed: Dict[str, bool] = {}
        for k, v in raw.items():
            var_name = str(k).strip()
            if not var_name:
                return None, "Empty variable name in assignment."
            b = _parse_bool_token(v)
            if b is None:
                return None, f"Invalid truth value '{v}' for variable '{var_name}'. Use T/F or True/False."
            parsed[var_name] = b
        return parsed, None

    text = str(raw).strip()
    if not text:
        return None, "Empty assignment provided."

    # Strip outer braces if student wrote {p=T, q=F}
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1].strip()
    if not text:
        return None, "Empty assignment provided."

    parsed = {}
    parts = [p.strip() for p in re.split(r"[,;\n]+", text) if p.strip()]
    for part in parts:
        if "=" not in part and ":" not in part:
            return None, f"Could not parse '{part}'. Expected format 'var=T' or 'var=F'."
        sep = "=" if "=" in part else ":"
        k, v = part.split(sep, 1)
        var_name = k.strip()
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", var_name):
            return None, f"Invalid variable name '{var_name}'."
        b = _parse_bool_token(v)
        if b is None:
            return None, f"Invalid truth value '{v.strip()}' for '{var_name}'. Use T/F or True/False."
        parsed[var_name] = b

    if not parsed:
        return None, "No variable assignments found."
    return parsed, None


def generate_dpll_trace(expr: Node) -> Dict[str, Any]:
    """
    Run DPLL on an expression and record step-by-step trace events
    (unit propagation, pure literal elimination, branching, conflict)
    for display in Review Mode.
    """
    ok, all_vars, err = check_variable_cap([expr])
    if not ok:
        return {"error": err, "steps": [], "model": None}

    cnf_node = to_cnf(expr)
    raw_clauses = get_clauses(cnf_node, "CNF")
    trace: List[str] = [f"CNF clauses: {raw_clauses}"]

    if not raw_clauses or raw_clauses == [["T"]]:
        model = {v: True for v in all_vars}
        trace.append("CNF is trivially True -> Satisfiable.")
        return {"cnf": str(cnf_node), "clauses": raw_clauses, "steps": trace, "model": model}
    if raw_clauses == [["F"]]:
        trace.append("CNF contains empty/contradictory clause -> Unsatisfiable.")
        return {"cnf": str(cnf_node), "clauses": raw_clauses, "steps": trace, "model": None}

    clauses = [set(c) for c in raw_clauses]

    def _trace_dpll(c_list: List[Set[str]], model: Dict[str, bool], depth: int) -> Optional[Dict[str, bool]]:
        indent = "  " * depth
        if not c_list:
            full = {v: model.get(v, True) for v in all_vars}
            trace.append(f"{indent}All clauses satisfied -> Model found: {_format_asgn(full)}")
            return full
        if any(len(c) == 0 for c in c_list):
            trace.append(f"{indent}Empty clause reached -> Conflict, backtrack.")
            return None

        units = [c for c in c_list if len(c) == 1]
        if units:
            unit_lit = next(iter(units[0]))
            is_neg = unit_lit.startswith("~")
            vname = unit_lit[1:] if is_neg else unit_lit
            vval = not is_neg
            trace.append(f"{indent}Unit Propagation: {unit_lit} => {vname}={'T' if vval else 'F'}")
            new_model = dict(model)
            new_model[vname] = vval
            opp = vname if is_neg else f"~{vname}"
            new_clauses = [c - {opp} for c in c_list if unit_lit not in c]
            return _trace_dpll(new_clauses, new_model, depth)

        all_lits: Set[str] = set().union(*c_list)
        for lit in sorted(all_lits):
            is_neg = lit.startswith("~")
            vname = lit[1:] if is_neg else lit
            opp = vname if is_neg else f"~{vname}"
            if opp not in all_lits:
                vval = not is_neg
                trace.append(f"{indent}Pure Literal Elimination: {lit} => {vname}={'T' if vval else 'F'}")
                new_model = dict(model)
                new_model[vname] = vval
                new_clauses = [c for c in c_list if lit not in c]
                return _trace_dpll(new_clauses, new_model, depth)

        chosen_var = next((v for v in all_vars if v not in model), None)
        if chosen_var is None:
            return model

        trace.append(f"{indent}Branch on {chosen_var}=T")
        m_t = dict(model)
        m_t[chosen_var] = True
        c_t = [c - {f"~{chosen_var}"} for c in c_list if chosen_var not in c]
        res = _trace_dpll(c_t, m_t, depth + 1)
        if res is not None:
            return res

        trace.append(f"{indent}Branch on {chosen_var}=F")
        m_f = dict(model)
        m_f[chosen_var] = False
        c_f = [c - {chosen_var} for c in c_list if f"~{chosen_var}" not in c]
        return _trace_dpll(c_f, m_f, depth + 1)

    solved_model = _trace_dpll(clauses, {}, 0)
    return {
        "cnf": str(cnf_node),
        "clauses": raw_clauses,
        "steps": trace,
        "model": solved_model,
    }


# =============================================================================
# 1. mcq_classify
# =============================================================================

def grade_mcq_classify(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """Grade Tautology / Contradiction / Contingency classification via classify()."""
    expr, err, col = safe_parse(question.get("expression", ""))
    if expr is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Question formula error: {err}", {"parse_error_col": col})

    ok, _, cap_err = check_variable_cap([expr])
    if not ok:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err or "Variable cap exceeded.")

    expected = classify(expr)
    dpll_info = generate_dpll_trace(expr)

    if student_answer is None or not str(student_answer).strip():
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No option selected. Expected classification: {expected}.",
            {"expected_answer": expected, "dpll_trace": dpll_info},
        )

    ans_norm = str(student_answer).strip().lower()
    mapping = {
        "tautology": "Tautology",
        "contradiction": "Contradiction",
        "contingency": "Satisfiable (contingency)",
        "satisfiable": "Satisfiable (contingency)",
        "satisfiable (contingency)": "Satisfiable (contingency)",
    }
    mapped_ans = mapping.get(ans_norm)

    if mapped_ans is None:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Unrecognized choice '{student_answer}'. Expected one of Tautology, Contradiction, Contingency.",
            {"expected_answer": expected, "dpll_trace": dpll_info},
        )

    sample_model = find_assignment(expr)
    neg_expr = Not(expr)
    counter_model = find_assignment(neg_expr)

    if mapped_ans == expected:
        witness_msg = ""
        if expected == "Satisfiable (contingency)":
            witness_msg = f" True at {_format_asgn(sample_model)}, False at {_format_asgn(counter_model)}."
        elif expected == "Tautology":
            witness_msg = " True under every truth assignment."
        else:
            witness_msg = " False under every truth assignment."
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"Correct: '{expr}' is a {expected}.{witness_msg}",
            {
                "expected_answer": expected,
                "sample_model": sample_model,
                "counter_model": counter_model,
                "dpll_trace": dpll_info,
            },
        )

    reason = ""
    if expected == "Tautology":
        reason = "The formula evaluates to True under every assignment."
    elif expected == "Contradiction":
        reason = "The formula evaluates to False under every assignment."
    else:
        reason = (
            f"The formula is True under {_format_asgn(sample_model)} "
            f"and False under {_format_asgn(counter_model)}."
        )

    return GradeResult(
        0.0,
        marks_max,
        "incorrect",
        f"Incorrect: you selected '{student_answer}', but '{expr}' is {expected}. {reason}",
        {
            "expected_answer": expected,
            "sample_model": sample_model,
            "counter_model": counter_model,
            "dpll_trace": dpll_info,
        },
    )


# =============================================================================
# 2. truth_table
# =============================================================================

def grade_truth_table(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """
    Grade a student-completed truth table grid.
    Awards marks per correct cell and reports the first wrong cell and sub-expression column.
    """
    expr, err, col = safe_parse(question.get("expression", ""))
    if expr is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Question formula error: {err}", {"parse_error_col": col})

    table_data = generate_table(expr)
    if table_data.get("error"):
        return GradeResult(0.0, marks_max, "limit_exceeded", table_data["error"])

    variables: List[str] = table_data["variables"]
    subs: List[Node] = table_data["subexpressions"]
    rows = table_data["rows"]
    fill_headers = [str(s) for s in subs] + [str(expr)]

    expected_grid: List[List[bool]] = []
    for r in rows:
        expected_grid.append(list(r["subs"]) + [r["result"]])

    num_rows = len(expected_grid)
    num_cols = len(fill_headers)
    total_cells = num_rows * num_cols

    if student_answer is None or student_answer == [] or student_answer == "":
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            "Truth table grid was left blank.",
            {
                "variables": variables,
                "headers": fill_headers,
                "expected_grid": [[format_bool(c) for c in r] for r in expected_grid],
            },
        )

    if not isinstance(student_answer, list) or len(student_answer) != num_rows:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Expected {num_rows} row(s) in truth table grid, received {len(student_answer) if isinstance(student_answer, list) else 'invalid format'}.",
            {
                "variables": variables,
                "headers": fill_headers,
                "expected_grid": [[format_bool(c) for c in r] for r in expected_grid],
            },
        )

    # Normalize student grid (allow either fill-columns-only or full-columns including variables)
    norm_student: List[List[Optional[bool]]] = []
    any_filled = False
    for r_idx, row in enumerate(student_answer):
        if not isinstance(row, list):
            return GradeResult(0.0, marks_max, "incorrect", f"Row {r_idx + 1} is not a list.")
        if len(row) == len(variables) + num_cols:
            row_cells = row[len(variables):]
        elif len(row) == num_cols:
            row_cells = row
        else:
            return GradeResult(
                0.0,
                marks_max,
                "incorrect",
                f"Row {r_idx + 1} has {len(row)} cell(s); expected {num_cols} column(s) ({', '.join(fill_headers)}).",
            )
        parsed_row: List[Optional[bool]] = []
        for cell in row_cells:
            b = _parse_bool_token(cell)
            if b is not None:
                any_filled = True
            parsed_row.append(b)
        norm_student.append(parsed_row)

    if not any_filled:
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            "Truth table grid has no filled cells.",
            {
                "variables": variables,
                "headers": fill_headers,
                "expected_grid": [[format_bool(c) for c in r] for r in expected_grid],
            },
        )

    correct_cells = 0
    first_wrong: Optional[Dict[str, Any]] = None

    for r_idx in range(num_rows):
        for c_idx in range(num_cols):
            exp_val = expected_grid[r_idx][c_idx]
            stud_val = norm_student[r_idx][c_idx]
            if stud_val is exp_val:
                correct_cells += 1
            elif first_wrong is None:
                first_wrong = {
                    "row": r_idx,
                    "col": c_idx,
                    "row_1based": r_idx + 1,
                    "col_1based": c_idx + 1,
                    "column_name": fill_headers[c_idx],
                    "assignment": rows[r_idx]["assignment"],
                    "expected": format_bool(exp_val),
                    "actual": format_bool(stud_val) if stud_val is not None else "blank",
                }

    marks_awarded = round(marks_max * (correct_cells / total_cells), 4) if total_cells > 0 else 0.0

    details = {
        "variables": variables,
        "headers": fill_headers,
        "assignments": [r["assignment"] for r in rows],
        "expected_grid": [[format_bool(c) for c in r] for r in expected_grid],
        "student_grid": [[format_bool(c) if c is not None else "" for c in r] for r in norm_student],
        "correct_cells": correct_cells,
        "total_cells": total_cells,
        "first_wrong_cell": first_wrong,
    }

    if correct_cells == total_cells:
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"All {total_cells} truth-table cells are correct.",
            details,
        )

    verdict = "partial" if correct_cells > 0 else "incorrect"
    fw = first_wrong
    expl = (
        f"{correct_cells}/{total_cells} cells correct. "
        f"First wrong cell at row {fw['row_1based']} ({_format_asgn(fw['assignment'])}), "
        f"sub-expression '{fw['column_name']}': expected {fw['expected']}, got {fw['actual']}."
    )
    return GradeResult(marks_awarded, marks_max, verdict, expl, details)


# =============================================================================
# 3. equivalence
# =============================================================================

def grade_equivalence(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """Grade 'Are A and B equivalent?' yes/no using truth-table comparison."""
    expr_a, err_a, col_a = safe_parse(question.get("expr_a", ""))
    expr_b, err_b, col_b = safe_parse(question.get("expr_b", ""))
    if expr_a is None or expr_b is None:
        return GradeResult(
            0.0,
            marks_max,
            "syntax_error",
            f"Question formula error: {err_a or err_b}",
            {"parse_error_col": col_a or col_b},
        )

    ok, _, cap_err = check_variable_cap([expr_a, expr_b])
    if not ok:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err or "Variable cap exceeded.")

    is_equiv = verify_equivalence(expr_a, expr_b)
    expected_str = "yes" if is_equiv else "no"
    diff_asgn = None if is_equiv else _find_distinguishing_assignment(expr_a, expr_b)

    if student_answer is None or not str(student_answer).strip():
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No answer selected. Expected: {'Yes (Equivalent)' if is_equiv else 'No (Not Equivalent)'}.",
            {"expected_answer": expected_str, "counterexample": diff_asgn},
        )

    ans_norm = str(student_answer).strip().lower()
    if ans_norm in ("yes", "y", "true", "equivalent", "1"):
        stud_bool = True
    elif ans_norm in ("no", "n", "false", "not equivalent", "0"):
        stud_bool = False
    else:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Unrecognized answer '{student_answer}'. Expected Yes or No.",
            {"expected_answer": expected_str, "counterexample": diff_asgn},
        )

    if stud_bool == is_equiv:
        if is_equiv:
            expl = f"Correct: '{expr_a}' and '{expr_b}' evaluate identically on all truth assignments."
        else:
            expl = (
                f"Correct: '{expr_a}' and '{expr_b}' are NOT equivalent "
                f"(they differ at {_format_asgn(diff_asgn)}: "
                f"A={'T' if evaluate(expr_a, diff_asgn) else 'F'}, "
                f"B={'T' if evaluate(expr_b, diff_asgn) else 'F'})."
            )
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            expl,
            {"expected_answer": expected_str, "counterexample": diff_asgn},
        )

    if is_equiv:
        expl = f"Incorrect: '{expr_a}' and '{expr_b}' ARE logically equivalent on all truth-table rows."
    else:
        expl = (
            f"Incorrect: '{expr_a}' and '{expr_b}' are NOT equivalent. "
            f"Counterexample {_format_asgn(diff_asgn)}: "
            f"A={'T' if evaluate(expr_a, diff_asgn) else 'F'}, "
            f"B={'T' if evaluate(expr_b, diff_asgn) else 'F'}."
        )
    return GradeResult(
        0.0,
        marks_max,
        "incorrect",
        expl,
        {"expected_answer": expected_str, "counterexample": diff_asgn},
    )


# =============================================================================
# 4. argument_validity
# =============================================================================

def grade_argument_validity(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """
    Grade Valid / Invalid + counterexample row (when Invalid).
    Any valid counterexample verified via evaluate() earns full marks.
    """
    raw_premises = question.get("premises", [])
    raw_concl = question.get("conclusion", "")

    premises: List[Node] = []
    for idx, p_str in enumerate(raw_premises, 1):
        p_node, err, col = safe_parse(p_str)
        if p_node is None:
            return GradeResult(0.0, marks_max, "syntax_error", f"Premise {idx} error: {err}", {"parse_error_col": col})
        premises.append(p_node)

    concl_node, err_c, col_c = safe_parse(raw_concl)
    if concl_node is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Conclusion error: {err_c}", {"parse_error_col": col_c})

    ok, all_vars, cap_err = check_variable_cap(premises + [concl_node])
    if not ok:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err or "Variable cap exceeded.")

    val_data = is_valid(premises, concl_node)
    actually_valid = val_data["is_valid"]
    ref_ce = val_data["counterexample"]
    proof_found, proof_steps = apply_rules(premises, concl_node) if actually_valid else (False, [])

    # Unpack student_answer (can be dict {"verdict": ..., "counterexample": ...} or string)
    if student_answer is None or student_answer == "":
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No validity selection provided. Expected: {'Valid' if actually_valid else 'Invalid'}.",
            {"expected_valid": actually_valid, "counterexample": ref_ce},
        )

    stud_verdict_raw: Optional[str] = None
    stud_ce_raw: Any = None
    if isinstance(student_answer, dict):
        stud_verdict_raw = student_answer.get("verdict")
        stud_ce_raw = student_answer.get("counterexample")
    else:
        s = str(student_answer).strip()
        if ":" in s:
            v_part, ce_part = s.split(":", 1)
            stud_verdict_raw = v_part.strip()
            stud_ce_raw = ce_part.strip()
        else:
            stud_verdict_raw = s

    if stud_verdict_raw is None or not str(stud_verdict_raw).strip():
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No validity selection provided. Expected: {'Valid' if actually_valid else 'Invalid'}.",
            {"expected_valid": actually_valid, "counterexample": ref_ce},
        )

    v_norm = str(stud_verdict_raw).strip().lower()
    if v_norm in ("valid", "v", "true"):
        stud_valid = True
    elif v_norm in ("invalid", "i", "false"):
        stud_valid = False
    else:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Unrecognized verdict '{stud_verdict_raw}'. Choose Valid or Invalid.",
            {"expected_valid": actually_valid, "counterexample": ref_ce},
        )

    # Case A: Argument is actually Valid
    if actually_valid:
        proof_strs = [str(st) for st in proof_steps] if proof_found else []
        if stud_valid:
            return GradeResult(
                marks_max,
                marks_max,
                "correct",
                f"Correct: the argument is Valid across {len(val_data['critical_rows'])} critical row(s).",
                {
                    "expected_valid": True,
                    "critical_rows_count": len(val_data["critical_rows"]),
                    "proof_steps": proof_strs,
                },
            )
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Incorrect: the argument is Valid (in every row where all premises are True, '{concl_node}' is also True).",
            {
                "expected_valid": True,
                "critical_rows_count": len(val_data["critical_rows"]),
                "proof_steps": proof_strs,
            },
        )

    # Case B: Argument is actually Invalid
    if stud_valid:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Incorrect: the argument is Invalid. Counterexample: {_format_asgn(ref_ce)} makes all premises True and conclusion '{concl_node}' False.",
            {"expected_valid": False, "counterexample": ref_ce},
        )

    # Student chose Invalid; must provide a valid counterexample
    if stud_ce_raw is None or (isinstance(stud_ce_raw, (dict, str)) and not str(stud_ce_raw).strip()) or stud_ce_raw == {}:
        return GradeResult(
            round(0.5 * marks_max, 4),
            marks_max,
            "partial",
            f"Identified Invalid correctly, but no counterexample row was provided. Example counterexample: {_format_asgn(ref_ce)}.",
            {"expected_valid": False, "counterexample": ref_ce},
        )

    ce_dict, ce_err = _parse_assignment_input(stud_ce_raw)
    if ce_dict is None:
        return GradeResult(
            round(0.5 * marks_max, 4),
            marks_max,
            "partial",
            f"Identified Invalid correctly, but counterexample could not be parsed ({ce_err}). Example: {_format_asgn(ref_ce)}.",
            {"expected_valid": False, "counterexample": ref_ce},
        )

    missing_vars = [v for v in all_vars if v not in ce_dict]
    if missing_vars:
        return GradeResult(
            round(0.5 * marks_max, 4),
            marks_max,
            "partial",
            f"Identified Invalid, but counterexample is missing variable(s): {', '.join(missing_vars)}. Example: {_format_asgn(ref_ce)}.",
            {"expected_valid": False, "counterexample": ref_ce, "student_counterexample": ce_dict},
        )

    # Verify student's counterexample using evaluate()
    failed_premises = [str(p) for p in premises if not evaluate(p, ce_dict)]
    concl_val = evaluate(concl_node, ce_dict)

    if not failed_premises and not concl_val:
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"Correct: Invalid argument verified with valid counterexample {_format_asgn(ce_dict)} (all premises True, conclusion False).",
            {"expected_valid": False, "counterexample": ce_dict},
        )

    reasons = []
    if failed_premises:
        reasons.append(f"premise(s) {', '.join(failed_premises)} evaluate to False")
    if concl_val:
        reasons.append(f"conclusion '{concl_node}' evaluates to True")
    return GradeResult(
        round(0.5 * marks_max, 4),
        marks_max,
        "partial",
        (
            f"Identified Invalid, but {_format_asgn(ce_dict)} is not a counterexample because "
            + " and ".join(reasons)
            + f". Valid counterexample: {_format_asgn(ref_ce)}."
        ),
        {"expected_valid": False, "counterexample": ref_ce, "student_counterexample": ce_dict},
    )


# =============================================================================
# 5. find_model
# =============================================================================

def grade_find_model(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """Grade satisfying truth assignment (accept any satisfying assignment)."""
    expr, err, col = safe_parse(question.get("expression", ""))
    if expr is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Question formula error: {err}", {"parse_error_col": col})

    ok, all_vars, cap_err = check_variable_cap([expr])
    if not ok:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err or "Variable cap exceeded.")

    dpll_info = generate_dpll_trace(expr)
    ref_model = dpll_info.get("model") or find_assignment(expr)

    if student_answer is None or (isinstance(student_answer, str) and not student_answer.strip()) or student_answer == {}:
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No assignment provided. Sample satisfying model: {_format_asgn(ref_model)}.",
            {"expected_model": ref_model, "dpll_trace": dpll_info},
        )

    if isinstance(student_answer, str) and student_answer.strip().lower() in ("none", "unsatisfiable", "unsat"):
        if ref_model is None:
            return GradeResult(
                marks_max,
                marks_max,
                "correct",
                "Correct: the formula is unsatisfiable (no model exists).",
                {"expected_model": None, "dpll_trace": dpll_info},
            )
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Incorrect: the formula IS satisfiable (e.g., {_format_asgn(ref_model)}).",
            {"expected_model": ref_model, "dpll_trace": dpll_info},
        )

    asgn, parse_err = _parse_assignment_input(student_answer)
    if asgn is None:
        return GradeResult(
            0.0,
            marks_max,
            "syntax_error",
            f"Invalid assignment format: {parse_err}",
            {"expected_model": ref_model, "dpll_trace": dpll_info},
        )

    missing = [v for v in all_vars if v not in asgn]
    if missing:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Missing assignment for variable(s): {', '.join(missing)}. Sample satisfying model: {_format_asgn(ref_model)}.",
            {"expected_model": ref_model, "dpll_trace": dpll_info},
        )

    if ref_model is None:
        return GradeResult(
            0.0,
            marks_max,
            "incorrect",
            f"Incorrect: '{expr}' is a contradiction (unsatisfiable under all assignments).",
            {"expected_model": None, "dpll_trace": dpll_info},
        )

    if evaluate(expr, asgn):
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"Correct: {_format_asgn(asgn)} satisfies '{expr}' (evaluates to True).",
            {"student_model": asgn, "expected_model": ref_model, "dpll_trace": dpll_info},
        )

    return GradeResult(
        0.0,
        marks_max,
        "incorrect",
        f"Incorrect: '{expr}' evaluates to False under {_format_asgn(asgn)}. Sample satisfying model: {_format_asgn(ref_model)}.",
        {"student_model": asgn, "expected_model": ref_model, "dpll_trace": dpll_info},
    )


# =============================================================================
# 6. normal_form
# =============================================================================

def grade_normal_form(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """
    Grade CNF or DNF conversion:
      - 50% for being structurally in the requested normal form (is_cnf / is_dnf)
      - 50% for being logically equivalent to the original expression
    """
    orig_expr, err_o, col_o = safe_parse(question.get("expression", ""))
    if orig_expr is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Question formula error: {err_o}", {"parse_error_col": col_o})

    target_form = str(question.get("target_form", "CNF")).strip().upper()
    if target_form not in ("CNF", "DNF"):
        target_form = "CNF"

    ok_orig, _, cap_err_orig = check_variable_cap([orig_expr])
    if not ok_orig:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err_orig or "Variable cap exceeded.")

    ref_nf = to_cnf(orig_expr) if target_form == "CNF" else to_dnf(orig_expr)

    if student_answer is None or not str(student_answer).strip():
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No {target_form} expression provided. Reference {target_form}: {ref_nf}.",
            {"expected_answer": str(ref_nf), "target_form": target_form},
        )

    stud_expr, err_s, col_s = safe_parse(str(student_answer))
    if stud_expr is None:
        return GradeResult(
            0.0,
            marks_max,
            "syntax_error",
            err_s or "Syntax error in expression.",
            {"parse_error_col": col_s, "expected_answer": str(ref_nf), "target_form": target_form},
        )

    ok_both, _, cap_err_both = check_variable_cap([orig_expr, stud_expr])
    if not ok_both:
        return GradeResult(
            0.0,
            marks_max,
            "limit_exceeded",
            cap_err_both or "Variable cap exceeded.",
            {"expected_answer": str(ref_nf), "target_form": target_form},
        )

    struct_ok = is_cnf(stud_expr) if target_form == "CNF" else is_dnf(stud_expr)
    equiv_ok = verify_equivalence(orig_expr, stud_expr)
    diff_asgn = None if equiv_ok else _find_distinguishing_assignment(orig_expr, stud_expr)

    marks_awarded = (0.5 * marks_max if struct_ok else 0.0) + (0.5 * marks_max if equiv_ok else 0.0)
    marks_awarded = round(marks_awarded, 4)

    details = {
        "target_form": target_form,
        "structural_ok": struct_ok,
        "equivalence_ok": equiv_ok,
        "counterexample": diff_asgn,
        "expected_answer": str(ref_nf),
    }

    if struct_ok and equiv_ok:
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"Correct: '{stud_expr}' is structurally in {target_form} and logically equivalent to '{orig_expr}'.",
            details,
        )

    if not struct_ok and equiv_ok:
        return GradeResult(
            marks_awarded,
            marks_max,
            "partial",
            (
                f"Partial (50%): '{stud_expr}' is logically equivalent to '{orig_expr}', "
                f"but failed the structural {target_form} check (contains non-{target_form} nesting or connectives). "
                f"Reference {target_form}: {ref_nf}."
            ),
            details,
        )

    if struct_ok and not equiv_ok:
        return GradeResult(
            marks_awarded,
            marks_max,
            "partial",
            (
                f"Partial (50%): '{stud_expr}' is structurally in {target_form}, "
                f"but failed logical equivalence (differs from '{orig_expr}' at {_format_asgn(diff_asgn)}). "
                f"Reference {target_form}: {ref_nf}."
            ),
            details,
        )

    return GradeResult(
        0.0,
        marks_max,
        "incorrect",
        (
            f"Incorrect: '{stud_expr}' failed both the structural {target_form} check "
            f"and logical equivalence (differs at {_format_asgn(diff_asgn)}). "
            f"Reference {target_form}: {ref_nf}."
        ),
        details,
    )


# =============================================================================
# 7. simplify
# =============================================================================

def grade_simplify(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """
    Grade simplification: logical equivalence + strictly fewer operators than original.
    """
    orig_expr, err_o, col_o = safe_parse(question.get("expression", ""))
    if orig_expr is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Question formula error: {err_o}", {"parse_error_col": col_o})

    ok_orig, _, cap_err_orig = check_variable_cap([orig_expr])
    if not ok_orig:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err_orig or "Variable cap exceeded.")

    orig_ops = count_operators(orig_expr)
    ref_steps = simplify(orig_expr)
    ref_final = ref_steps[-1][1] if ref_steps else orig_expr

    if student_answer is None or not str(student_answer).strip():
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            f"No simplified formula provided. Reference simplified form: {ref_final}.",
            {"expected_answer": str(ref_final), "orig_operators": orig_ops},
        )

    stud_expr, err_s, col_s = safe_parse(str(student_answer))
    if stud_expr is None:
        return GradeResult(
            0.0,
            marks_max,
            "syntax_error",
            err_s or "Syntax error in expression.",
            {"parse_error_col": col_s, "expected_answer": str(ref_final)},
        )

    ok_both, _, cap_err_both = check_variable_cap([orig_expr, stud_expr])
    if not ok_both:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err_both or "Variable cap exceeded.")

    stud_ops = count_operators(stud_expr)
    equiv_ok = verify_equivalence(orig_expr, stud_expr)
    fewer_ops = stud_ops < orig_ops
    diff_asgn = None if equiv_ok else _find_distinguishing_assignment(orig_expr, stud_expr)

    details = {
        "orig_operators": orig_ops,
        "student_operators": stud_ops,
        "equivalence_ok": equiv_ok,
        "fewer_operators": fewer_ops,
        "counterexample": diff_asgn,
        "expected_answer": str(ref_final),
        "reference_steps": [(r, str(e)) for r, e in ref_steps],
    }

    if equiv_ok and fewer_ops:
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"Correct: '{stud_expr}' is equivalent to '{orig_expr}' and reduces operators from {orig_ops} to {stud_ops}.",
            details,
        )

    if equiv_ok and not fewer_ops:
        return GradeResult(
            round(0.5 * marks_max, 4),
            marks_max,
            "partial",
            (
                f"Partial (50%): '{stud_expr}' is logically equivalent to '{orig_expr}', "
                f"but uses {stud_ops} operator(s) vs {orig_ops} in the original (must have strictly fewer operators). "
                f"Reference: {ref_final}."
            ),
            details,
        )

    return GradeResult(
        0.0,
        marks_max,
        "incorrect",
        (
            f"Incorrect: '{stud_expr}' is not logically equivalent to '{orig_expr}' "
            f"(differs at {_format_asgn(diff_asgn)}). Reference simplified form: {ref_final}."
        ),
        details,
    )


# =============================================================================
# 8. proof
# =============================================================================

_RULE_ALIASES = {
    "premise": "Premise",
    "prem": "Premise",
    "given": "Premise",
    "simplification": "Simplification",
    "simp": "Simplification",
    "double negation": "Double Negation",
    "dn": "Double Negation",
    "double negation elimination": "Double Negation",
    "modus ponens": "Modus Ponens",
    "mp": "Modus Ponens",
    "modus tollens": "Modus Tollens",
    "mt": "Modus Tollens",
    "hypothetical syllogism": "Hypothetical Syllogism",
    "hs": "Hypothetical Syllogism",
    "disjunctive syllogism": "Disjunctive Syllogism",
    "ds": "Disjunctive Syllogism",
    "conjunction": "Conjunction",
    "conj": "Conjunction",
}


def _normalize_rule(rule_str: str) -> Optional[str]:
    cleaned = re.sub(r"[^a-z\s]", "", rule_str.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    return _RULE_ALIASES.get(cleaned)


def _parse_cited_lines(raw_cited: Any) -> Tuple[List[int], Optional[str]]:
    if raw_cited is None:
        return [], None
    if isinstance(raw_cited, list):
        out = []
        for item in raw_cited:
            try:
                out.append(int(item))
            except (TypeError, ValueError):
                return [], f"Invalid cited line '{item}'."
        return out, None
    s = str(raw_cited).strip()
    if not s or s in ("-", "none", "N/A", "n/a"):
        return [], None
    nums = re.findall(r"\d+", s)
    if not nums and s:
        return [], f"Could not parse cited line numbers from '{s}'."
    return [int(x) for x in nums], None


def _parse_proof_lines(raw_answer: Any) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """
    Parse student proof answer into a list of dicts:
      {'line_num': Optional[int], 'formula': str, 'rule': str, 'cited': Any}
    Accepts either a list of dicts or multiline string 'formula | rule | cited lines'.
    """
    if raw_answer is None:
        return [], None

    if isinstance(raw_answer, list):
        lines_out = []
        for idx, item in enumerate(raw_answer, 1):
            if isinstance(item, dict):
                lines_out.append({
                    "line_num": item.get("line_num") or item.get("line") or None,
                    "formula": str(item.get("formula", "")).strip(),
                    "rule": str(item.get("rule", "")).strip(),
                    "cited": item.get("cited", item.get("cited_lines", "")),
                })
            else:
                parsed, err = _parse_proof_lines(str(item))
                if err:
                    return [], err
                lines_out.extend(parsed)
        return [l for l in lines_out if l["formula"] or l["rule"]], None

    text = str(raw_answer).strip()
    if not text:
        return [], None

    lines_out = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Optional leading line number like "1." or "1:" or "Step 1:"
        explicit_num = None
        m = re.match(r"^(?:step\s+)?(\d+)\s*[.:)]\s*(.+)$", line, flags=re.IGNORECASE)
        if m:
            explicit_num = int(m.group(1))
            line = m.group(2).strip()

        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2:
            return [], f"Line '{raw_line}' must follow 'formula | rule | cited lines' format."
        # Disjunctions in formulas also use '|'; parse from the right so formulas like 'p | q' stay intact.
        if len(parts) == 2:
            formula_str, rule_str = parts[0], parts[1]
            cited_str = ""
        elif _normalize_rule(parts[-1]) is not None:
            formula_str = " | ".join(parts[:-1])
            rule_str = parts[-1]
            cited_str = ""
        else:
            formula_str = " | ".join(parts[:-2])
            rule_str = parts[-2]
            cited_str = parts[-1]
        lines_out.append({
            "line_num": explicit_num,
            "formula": formula_str,
            "rule": rule_str,
            "cited": cited_str,
        })
    return lines_out, None


def _validate_rule_application(
    rule: str,
    formula: Node,
    cited_nodes: List[Node],
    premise_nodes: List[Node],
) -> Tuple[bool, str]:
    """Validate one proof step against the 7 supported inference rules (plus Premise)."""
    if rule == "Premise":
        if any(formula == p for p in premise_nodes):
            return True, "Valid premise."
        return False, f"'{formula}' is not among the given premises."

    if rule == "Simplification":
        if len(cited_nodes) != 1:
            return False, "Simplification requires exactly 1 cited line (P & Q)."
        src = cited_nodes[0]
        if not isinstance(src, And):
            return False, f"Cited formula '{src}' is not a conjunction (P & Q)."
        if formula == src.left or formula == src.right:
            return True, "Valid Simplification."
        return False, f"'{formula}' is neither left nor right conjunct of '{src}'."

    if rule == "Double Negation":
        if len(cited_nodes) != 1:
            return False, "Double Negation requires exactly 1 cited line (~~P)."
        src = cited_nodes[0]
        if isinstance(src, Not) and isinstance(src.operand, Not) and formula == src.operand.operand:
            return True, "Valid Double Negation."
        return False, f"Double Negation requires '~~P' producing 'P' (got '{src}' -> '{formula}')."

    if rule == "Modus Ponens":
        if len(cited_nodes) != 2:
            return False, "Modus Ponens requires 2 cited lines (P -> Q, P)."
        a, b = cited_nodes
        for imp, ant in ((a, b), (b, a)):
            if isinstance(imp, Implies) and imp.left == ant and formula == imp.right:
                return True, "Valid Modus Ponens."
        return False, f"Cited lines '{a}' and '{b}' do not match Modus Ponens for '{formula}'."

    if rule == "Modus Tollens":
        if len(cited_nodes) != 2:
            return False, "Modus Tollens requires 2 cited lines (P -> Q, ~Q)."
        a, b = cited_nodes
        for imp, neg_q in ((a, b), (b, a)):
            if isinstance(imp, Implies) and _is_negation_of(neg_q, imp.right):
                expected_neg_p = _make_negation(imp.left)
                if formula == expected_neg_p or formula == Not(imp.left):
                    return True, "Valid Modus Tollens."
        return False, f"Cited lines '{a}' and '{b}' do not match Modus Tollens for '{formula}'."

    if rule == "Hypothetical Syllogism":
        if len(cited_nodes) != 2:
            return False, "Hypothetical Syllogism requires 2 cited lines (P -> Q, Q -> R)."
        a, b = cited_nodes
        for first, second in ((a, b), (b, a)):
            if isinstance(first, Implies) and isinstance(second, Implies):
                if first.right == second.left and formula == Implies(first.left, second.right):
                    return True, "Valid Hypothetical Syllogism."
        return False, f"Cited lines '{a}' and '{b}' do not chain via Hypothetical Syllogism to '{formula}'."

    if rule == "Disjunctive Syllogism":
        if len(cited_nodes) != 2:
            return False, "Disjunctive Syllogism requires 2 cited lines (P | Q, ~P)."
        a, b = cited_nodes
        for disj, neg in ((a, b), (b, a)):
            if isinstance(disj, Or):
                if _is_negation_of(neg, disj.left) and formula == disj.right:
                    return True, "Valid Disjunctive Syllogism."
                if _is_negation_of(neg, disj.right) and formula == disj.left:
                    return True, "Valid Disjunctive Syllogism."
        return False, f"Cited lines '{a}' and '{b}' do not yield '{formula}' by Disjunctive Syllogism."

    if rule == "Conjunction":
        if len(cited_nodes) != 2:
            return False, "Conjunction requires 2 cited lines (P, Q)."
        a, b = cited_nodes
        if formula == And(a, b) or formula == And(b, a):
            return True, "Valid Conjunction."
        return False, f"'{formula}' is not the conjunction of '{a}' and '{b}'."

    return False, f"Unsupported rule '{rule}'."


def grade_proof(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """
    Grade a numbered natural deduction proof:
      - Each line is 'formula | rule | cited lines'
      - Validates against the 7 supported rules (+ Premise)
      - Awards partial marks per valid derived step; full marks if conclusion is reached validly.
    """
    raw_premises = question.get("premises", [])
    raw_concl = question.get("conclusion", "")

    premise_nodes: List[Node] = []
    for idx, p_str in enumerate(raw_premises, 1):
        p_node, err, col = safe_parse(p_str)
        if p_node is None:
            return GradeResult(0.0, marks_max, "syntax_error", f"Premise {idx} error: {err}", {"parse_error_col": col})
        premise_nodes.append(p_node)

    concl_node, err_c, col_c = safe_parse(raw_concl)
    if concl_node is None:
        return GradeResult(0.0, marks_max, "syntax_error", f"Conclusion error: {err_c}", {"parse_error_col": col_c})

    ok_q, _, cap_err_q = check_variable_cap(premise_nodes + [concl_node])
    if not ok_q:
        return GradeResult(0.0, marks_max, "limit_exceeded", cap_err_q or "Variable cap exceeded.")

    ref_found, ref_steps = apply_rules(premise_nodes, concl_node)
    ref_step_strs = [str(s) for s in ref_steps] if ref_found else []
    ref_derived_count = max(1, sum(1 for s in ref_steps if s.rule_name != "Premise")) if ref_found else 1

    parsed_lines, line_fmt_err = _parse_proof_lines(student_answer)
    if line_fmt_err:
        return GradeResult(
            0.0,
            marks_max,
            "syntax_error",
            line_fmt_err,
            {"reference_proof": ref_step_strs},
        )

    if not parsed_lines:
        return GradeResult(
            0.0,
            marks_max,
            "unattempted",
            "No proof steps submitted.",
            {"reference_proof": ref_step_strs},
        )

    # Determine if student included Premise lines or started directly with derived steps
    first_rule = _normalize_rule(parsed_lines[0]["rule"])
    line_table: Dict[int, Dict[str, Any]] = {}
    if first_rule != "Premise":
        for p_idx, p_node in enumerate(premise_nodes, 1):
            line_table[p_idx] = {
                "line_num": p_idx,
                "node": p_node,
                "rule": "Premise",
                "valid": True,
                "is_premise": True,
                "reason": "Given premise.",
            }
        next_default_num = len(premise_nodes) + 1
    else:
        next_default_num = 1

    line_reports: List[Dict[str, Any]] = []
    valid_derived = 0
    invalid_lines = 0
    conclusion_reached_validly = False
    first_failed: Optional[Dict[str, Any]] = None
    all_parsed_nodes = list(premise_nodes) + [concl_node]

    for item in parsed_lines:
        lnum = item["line_num"] if item["line_num"] is not None else next_default_num
        next_default_num = max(next_default_num + 1, lnum + 1)

        f_node, f_err, f_col = safe_parse(item["formula"])
        if f_node is None:
            invalid_lines += 1
            reason = f"Line {lnum} formula {f_err}"
            rep = {"line_num": lnum, "formula": item["formula"], "rule": item["rule"], "valid": False, "reason": reason, "parse_error_col": f_col}
            line_reports.append(rep)
            line_table[lnum] = {"line_num": lnum, "node": None, "rule": item["rule"], "valid": False, "is_premise": False}
            if first_failed is None:
                first_failed = rep
            continue

        all_parsed_nodes.append(f_node)
        ok_cap, _, cap_err = check_variable_cap(all_parsed_nodes)
        if not ok_cap:
            return GradeResult(0.0, marks_max, "limit_exceeded", cap_err or "Variable cap exceeded.")

        norm_rule = _normalize_rule(item["rule"])
        if norm_rule is None:
            invalid_lines += 1
            reason = f"Line {lnum}: unsupported rule '{item['rule']}'. Supported: Simplification, Double Negation, Modus Ponens, Modus Tollens, Hypothetical Syllogism, Disjunctive Syllogism, Conjunction (or Premise)."
            rep = {"line_num": lnum, "formula": str(f_node), "rule": item["rule"], "valid": False, "reason": reason}
            line_reports.append(rep)
            line_table[lnum] = {"line_num": lnum, "node": f_node, "rule": item["rule"], "valid": False, "is_premise": False}
            if first_failed is None:
                first_failed = rep
            continue

        cited_nums, cited_err = _parse_cited_lines(item["cited"])
        if cited_err:
            invalid_lines += 1
            reason = f"Line {lnum}: {cited_err}"
            rep = {"line_num": lnum, "formula": str(f_node), "rule": norm_rule, "valid": False, "reason": reason}
            line_reports.append(rep)
            line_table[lnum] = {"line_num": lnum, "node": f_node, "rule": norm_rule, "valid": False, "is_premise": False}
            if first_failed is None:
                first_failed = rep
            continue

        # Validate cited line references (must precede lnum and be valid)
        cited_nodes: List[Node] = []
        ref_error = None
        if norm_rule != "Premise":
            for c_num in cited_nums:
                if c_num >= lnum:
                    ref_error = f"Line {lnum} cites line {c_num}, which is not an earlier line."
                    break
                if c_num not in line_table or not line_table[c_num]["valid"] or line_table[c_num]["node"] is None:
                    ref_error = f"Line {lnum} cites invalid or missing line {c_num}."
                    break
                cited_nodes.append(line_table[c_num]["node"])

        if ref_error:
            invalid_lines += 1
            rep = {"line_num": lnum, "formula": str(f_node), "rule": norm_rule, "valid": False, "reason": ref_error}
            line_reports.append(rep)
            line_table[lnum] = {"line_num": lnum, "node": f_node, "rule": norm_rule, "valid": False, "is_premise": False}
            if first_failed is None:
                first_failed = rep
            continue

        step_ok, step_msg = _validate_rule_application(norm_rule, f_node, cited_nodes, premise_nodes)
        rep = {
            "line_num": lnum,
            "formula": str(f_node),
            "rule": norm_rule,
            "cited": cited_nums,
            "valid": step_ok,
            "reason": step_msg if step_ok else f"Line {lnum}: {step_msg}",
        }
        line_reports.append(rep)
        line_table[lnum] = {
            "line_num": lnum,
            "node": f_node,
            "rule": norm_rule,
            "valid": step_ok,
            "is_premise": (norm_rule == "Premise"),
        }

        if step_ok:
            if norm_rule != "Premise":
                valid_derived += 1
            if f_node == concl_node and (norm_rule != "Premise" or concl_node in premise_nodes):
                conclusion_reached_validly = True
        else:
            invalid_lines += 1
            if first_failed is None:
                first_failed = rep

    details = {
        "line_reports": line_reports,
        "valid_derived_steps": valid_derived,
        "invalid_lines": invalid_lines,
        "conclusion_reached": conclusion_reached_validly,
        "failed_rule_line": first_failed,
        "reference_proof": ref_step_strs,
    }

    if conclusion_reached_validly and invalid_lines == 0:
        return GradeResult(
            marks_max,
            marks_max,
            "correct",
            f"Proof valid: derived target conclusion '{concl_node}' in {valid_derived} valid deduction step(s).",
            details,
        )

    if conclusion_reached_validly and invalid_lines > 0:
        # Conclusion derived via valid lines, though unused invalid lines exist
        penalty_ratio = max(0.5, (valid_derived) / (valid_derived + invalid_lines))
        marks_awarded = round(marks_max * penalty_ratio, 4)
        return GradeResult(
            marks_awarded,
            marks_max,
            "partial",
            (
                f"Conclusion '{concl_node}' reached, but {invalid_lines} invalid line(s) were included. "
                f"First failed line: {first_failed['reason']}"
            ),
            details,
        )

    if valid_derived > 0:
        # Partial credit for valid intermediate derived steps (capped at 75% since conclusion not reached)
        denom = max(ref_derived_count, valid_derived + invalid_lines + 1)
        marks_awarded = round(min(0.75 * marks_max, marks_max * (valid_derived / denom)), 4)
        fail_note = f" First failed line: {first_failed['reason']}" if first_failed else ""
        return GradeResult(
            marks_awarded,
            marks_max,
            "partial",
            f"Partial credit: {valid_derived} valid step(s), but conclusion '{concl_node}' was not derived.{fail_note}",
            details,
        )

    fail_note = first_failed["reason"] if first_failed else f"Conclusion '{concl_node}' was not derived."
    return GradeResult(
        0.0,
        marks_max,
        "incorrect",
        f"Proof invalid: {fail_note}",
        details,
    )


# =============================================================================
# Unified Dispatcher
# =============================================================================

GRADER_MAP = {
    "mcq_classify": grade_mcq_classify,
    "truth_table": grade_truth_table,
    "equivalence": grade_equivalence,
    "argument_validity": grade_argument_validity,
    "find_model": grade_find_model,
    "normal_form": grade_normal_form,
    "simplify": grade_simplify,
    "proof": grade_proof,
}


def grade_question(question: Dict[str, Any], student_answer: Any, marks_max: float = 4.0) -> GradeResult:
    """Dispatch a question dict and student answer to the appropriate grader."""
    q_type = question.get("type")
    if q_type not in GRADER_MAP:
        raise ValueError(f"Unsupported question type: '{q_type}'")
    return GRADER_MAP[q_type](question, student_answer, marks_max=marks_max)
