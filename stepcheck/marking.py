"""
stepcheck/marking.py - Rubric-Based Marking Engine with Error-Carried-Forward (ECF)
and Evaluator Overrides.

Every awarded or deducted mark includes an explicit plain-language reason string
for the human evaluator.
"""

import os
import sys
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import And, Const, Node, Not, Or, Var
from truth_table import format_bool, generate_table

from stepcheck.step_checker import check_step_chain, safe_parse_step


@dataclass
class RubricConfig:
    step_marks: float = 4.0
    method_marks: float = 2.0
    final_answer_marks: float = 2.0
    presentation_marks: float = 1.0
    unjustified_partial_ratio: float = 0.5  # 50% default for VALID_UNJUSTIFIED

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "RubricConfig":
        if not data:
            return cls()
        return cls(
            step_marks=float(data.get("step_marks", 4.0)),
            method_marks=float(data.get("method_marks", 2.0)),
            final_answer_marks=float(data.get("final_answer_marks", 2.0)),
            presentation_marks=float(data.get("presentation_marks", 1.0)),
            unjustified_partial_ratio=float(data.get("unjustified_partial_ratio", 0.5)),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_marks": self.step_marks,
            "method_marks": self.method_marks,
            "final_answer_marks": self.final_answer_marks,
            "presentation_marks": self.presentation_marks,
            "unjustified_partial_ratio": self.unjustified_partial_ratio,
            "total_max": round(
                self.step_marks + self.method_marks + self.final_answer_marks + self.presentation_marks,
                2,
            ),
        }


@dataclass
class EvaluatorOverride:
    line_num: int
    marks_awarded: float
    comment: str = ""


def _is_literal(node: Node) -> bool:
    return isinstance(node, (Var, Const)) or (isinstance(node, Not) and isinstance(node.operand, (Var, Const)))


def _is_cnf_clause(node: Node) -> bool:
    if _is_literal(node):
        return True
    if isinstance(node, Or):
        return _is_cnf_clause(node.left) and _is_cnf_clause(node.right)
    return False


def _is_cnf(node: Node) -> bool:
    if _is_cnf_clause(node):
        return True
    if isinstance(node, And):
        return _is_cnf(node.left) and _is_cnf(node.right)
    return False


def _is_dnf_term(node: Node) -> bool:
    if _is_literal(node):
        return True
    if isinstance(node, And):
        return _is_dnf_term(node.left) and _is_dnf_term(node.right)
    return False


def _is_dnf(node: Node) -> bool:
    if _is_dnf_term(node):
        return True
    if isinstance(node, Or):
        return _is_dnf(node.left) and _is_dnf(node.right)
    return False


def _grade_truth_table_script(
    question: Dict[str, Any],
    student_grid: Any,
    rubric: RubricConfig,
) -> Dict[str, Any]:
    expr, err, col, _ = safe_parse_step(question.get("start_expr") or question.get("expression", ""), "equivalence_proof")
    max_total = rubric.step_marks + rubric.method_marks + rubric.final_answer_marks + rubric.presentation_marks
    if expr is None:
        return {
            "question_id": question.get("id"),
            "question_type": "truth_table",
            "needs_human_review": True,
            "review_reasons": [f"Question expression error: {err} (col {col})"],
            "steps": [],
            "rubric": rubric.to_dict(),
            "breakdown": {"step_marks": 0.0, "method_marks": 0.0, "final_answer_marks": 0.0, "presentation_marks": 0.0},
            "total_awarded": 0.0,
            "total_max": max_total,
            "summary_reason": err,
        }

    tdata = generate_table(expr)
    if tdata.get("error"):
        return {
            "question_id": question.get("id"),
            "question_type": "truth_table",
            "needs_human_review": True,
            "review_reasons": [tdata["error"]],
            "steps": [],
            "rubric": rubric.to_dict(),
            "breakdown": {"step_marks": 0.0, "method_marks": 0.0, "final_answer_marks": 0.0, "presentation_marks": 0.0},
            "total_awarded": 0.0,
            "total_max": max_total,
            "summary_reason": tdata["error"],
        }

    rows = tdata["rows"]
    subs = tdata["subexpressions"]
    headers = [str(s) for s in subs] + [str(expr)]
    expected_grid = [[format_bool(v) for v in (list(r["subs"]) + [r["result"]])] for r in rows]
    num_rows, num_cols = len(expected_grid), len(headers)
    total_cells = num_rows * num_cols

    correct_cells = 0
    first_wrong = None
    step_rows = []
    if isinstance(student_grid, list) and len(student_grid) == num_rows:
        for r_idx in range(num_rows):
            s_row = student_grid[r_idx] if isinstance(student_grid[r_idx], list) else []
            if len(s_row) == len(tdata["variables"]) + num_cols:
                s_row = s_row[len(tdata["variables"]):]
            row_ok = True
            for c_idx in range(num_cols):
                raw_c = str(s_row[c_idx]).strip().upper() if c_idx < len(s_row) else ""
                if raw_c in ("TRUE", "1"):
                    raw_c = "T"
                elif raw_c in ("FALSE", "0"):
                    raw_c = "F"
                exp_c = expected_grid[r_idx][c_idx]
                if raw_c == exp_c:
                    correct_cells += 1
                else:
                    row_ok = False
                    if first_wrong is None:
                        first_wrong = {
                            "row": r_idx + 1,
                            "col": c_idx + 1,
                            "column_name": headers[c_idx],
                            "expected": exp_c,
                            "actual": raw_c or "blank",
                        }
            step_rows.append({
                "line_num": r_idx + 1,
                "formula": " | ".join(str(x) for x in s_row),
                "cited_law": "Row evaluation",
                "verdict": "VALID_JUSTIFIED" if row_ok else "INVALID",
                "detected_laws": ["Truth-Table Row"],
                "law_mismatch": False,
                "marks_awarded": round((rubric.step_marks / num_rows) if row_ok else 0.0, 2),
                "marks_max": round(rubric.step_marks / num_rows, 2),
                "reason": "Row matches truth table." if row_ok else f"Row {r_idx + 1} has incorrect cell(s).",
            })

    ratio = correct_cells / total_cells if total_cells > 0 else 0.0
    step_pts = round(rubric.step_marks * ratio, 2)
    method_pts = round(rubric.method_marks * (1.0 if ratio >= 0.5 else ratio), 2)
    final_pts = round(rubric.final_answer_marks if correct_cells == total_cells else 0.0, 2)
    pres_pts = round(rubric.presentation_marks if correct_cells > 0 else 0.0, 2)
    total_pts = round(step_pts + method_pts + final_pts + pres_pts, 2)

    reason = (
        f"All {total_cells} truth-table cells verified."
        if correct_cells == total_cells
        else f"{correct_cells}/{total_cells} cells correct. First error at row {first_wrong['row']}, column '{first_wrong['column_name']}'."
        if first_wrong
        else "Truth table missing or malformed."
    )

    return {
        "question_id": question.get("id"),
        "question_type": "truth_table",
        "needs_human_review": first_wrong is None and correct_cells == 0,
        "review_reasons": [] if correct_cells > 0 else ["Empty or malformed truth-table submission."],
        "steps": step_rows,
        "truth_table_details": {
            "variables": tdata["variables"],
            "headers": headers,
            "expected_grid": expected_grid,
            "first_wrong_cell": first_wrong,
            "correct_cells": correct_cells,
            "total_cells": total_cells,
        },
        "rubric": rubric.to_dict(),
        "breakdown": {
            "step_marks": step_pts,
            "method_marks": method_pts,
            "final_answer_marks": final_pts,
            "presentation_marks": pres_pts,
        },
        "total_awarded": total_pts,
        "total_max": round(max_total, 2),
        "summary_reason": reason,
    }


def grade_script(
    question: Dict[str, Any],
    student_lines: List[Dict[str, Any]],
    truth_table_grid: Any = None,
    rubric: Optional[RubricConfig] = None,
) -> Dict[str, Any]:
    """
    Grade a complete student script for a question and propose step-wise,
    method, final-answer, and presentation marks with evaluator reason strings.
    """
    r = rubric or RubricConfig.from_dict(question.get("rubric"))
    q_type = question.get("type", "equivalence_proof")

    if q_type == "truth_table":
        return _grade_truth_table_script(question, truth_table_grid, r)

    chain = check_step_chain(question, student_lines)
    steps = chain["steps"]

    # Identify which steps are actual working steps vs restated Given/LHS line 1
    working_indices = [
        i for i, st in enumerate(steps)
        if not (i == 0 and st.get("detected_laws") == ["Given"])
    ]
    num_working = max(1, len(working_indices))
    per_step_max = r.step_marks / num_working

    step_marks_total = 0.0
    justified_count = 0
    unjustified_count = 0
    invalid_count = 0
    unparseable_count = 0
    mismatch_count = 0
    review_reasons: List[str] = []

    for i, st in enumerate(steps):
        verdict = st["verdict"]
        if i not in working_indices:
            st["marks_awarded"] = 0.0
            st["marks_max"] = 0.0
            st["reason"] = "Starting expression restated (no step marks allocated)."
            continue

        st["marks_max"] = round(per_step_max, 2)

        if verdict == "VALID_JUSTIFIED":
            justified_count += 1
            pts = per_step_max
            laws_str = ", ".join(st.get("detected_laws", []))
            ecf_tag = "[ECF] " if st.get("ecf_applied") else ""
            if st.get("law_mismatch"):
                mismatch_count += 1
                pts = per_step_max * 0.75
                st["reason"] = (
                    f"{ecf_tag}Formula step is valid ({laws_str}), but cited '{st.get('cited_law')}' "
                    f"does not match detected law (25% step deduction)."
                )
            else:
                st["reason"] = f"{ecf_tag}Valid step justified by {laws_str}."
            st["marks_awarded"] = round(pts, 2)
            step_marks_total += pts

        elif verdict == "VALID_UNJUSTIFIED":
            unjustified_count += 1
            ecf_tag = "[ECF] " if st.get("ecf_applied") else ""
            pts = per_step_max * r.unjustified_partial_ratio
            st["marks_awarded"] = round(pts, 2)
            step_marks_total += pts
            if st.get("law_mismatch"):
                mismatch_count += 1
            review_reasons.append(f"Line {st['line_num']} is semantically valid but skipped intermediate law(s).")
            st["reason"] = (
                f"{ecf_tag}Equivalent to previous line, but no single law transforms it "
                f"(skipped step: {int(r.unjustified_partial_ratio * 100)}% partial step credit)."
            )

        elif verdict == "INVALID":
            invalid_count += 1
            st["marks_awarded"] = 0.0
            err_cls = st.get("error_classification") or {}
            st["reason"] = (
                f"Invalid step ({err_cls.get('mistake_label', 'non-equivalent')}). "
                f"Counterexample: {st.get('counterexample')}. "
                f"Subsequent steps evaluated with Error-Carried-Forward."
            )

        elif verdict == "UNPARSEABLE":
            unparseable_count += 1
            st["marks_awarded"] = 0.0
            col = st.get("parse_error_col")
            review_reasons.append(f"Line {st['line_num']} failed to parse at column {col}.")
            st["reason"] = f"Syntax error at column {col}: {st.get('mismatch_note')}"

    step_marks_total = round(min(r.step_marks, step_marks_total), 2)

    # Method marks: based on proportion of valid steps vs working steps
    valid_steps = justified_count + 0.5 * unjustified_count
    if len(working_indices) == 0 or not steps:
        method_pts = 0.0
        method_reason = "No working steps provided."
    elif invalid_count == 0 and unparseable_count == 0 and justified_count >= 1 and unjustified_count == 0:
        method_pts = round(r.method_marks, 2)
        method_reason = "Consistent valid rewrite/deduction method throughout."
    else:
        ratio = max(0.0, min(1.0, valid_steps / num_working))
        method_pts = round(r.method_marks * ratio, 2)
        method_reason = f"Proportional method marks ({justified_count} justified, {unjustified_count} jumped, {invalid_count} invalid)."

    # Final answer marks
    final_pts = 0.0
    final_reason = "Final line does not match the answer key."
    final_ast_str = chain.get("final_ast")
    if chain.get("final_matches_key") and final_ast_str:
        if q_type == "normal_form_steps":
            target_form = str(question.get("target_form", "CNF")).upper()
            last_node, _, _, _ = safe_parse_step(final_ast_str, "equivalence_proof")
            struct_ok = (_is_cnf(last_node) if target_form == "CNF" else _is_dnf(last_node)) if last_node else False
            if struct_ok:
                final_pts = round(r.final_answer_marks, 2)
                final_reason = f"Final line is structurally in {target_form} and logically equivalent to answer key."
            else:
                final_pts = round(r.final_answer_marks * 0.5, 2)
                final_reason = f"Final line is logically equivalent to answer key, but not structurally in {target_form} (50% final marks)."
        else:
            final_pts = round(r.final_answer_marks, 2)
            final_reason = "Final answer is logically equivalent to the official answer key."
    elif chain.get("ecf_used"):
        final_reason = "Final answer differs from official key due to earlier invalid step (step marks protected by ECF)."

    # Presentation marks
    if r.presentation_marks <= 0:
        pres_pts = 0.0
        pres_reason = "Presentation marks not configured in rubric."
    elif not steps:
        pres_pts = 0.0
        pres_reason = "No working submitted."
    elif unparseable_count == 0 and mismatch_count == 0 and invalid_count == 0:
        pres_pts = round(r.presentation_marks, 2)
        pres_reason = "Clean notation with accurate law citations."
    elif unparseable_count == 0 and mismatch_count == 0:
        pres_pts = round(r.presentation_marks * 0.5, 2)
        pres_reason = "Readable notation with accurate citations where applicable (50% presentation)."
    else:
        pres_pts = 0.0
        pres_reason = f"Deducted for {unparseable_count} syntax error(s) and {mismatch_count} law citation mismatch(es)."

    total_awarded = round(step_marks_total + method_pts + final_pts + pres_pts, 2)
    total_max = round(r.step_marks + r.method_marks + r.final_answer_marks + r.presentation_marks, 2)
    needs_human_review = unparseable_count > 0 or unjustified_count > 0 or mismatch_count > 0

    return {
        "question_id": question.get("id"),
        "question_type": q_type,
        "start_ast": chain.get("start_ast"),
        "start_translation": chain.get("start_translation"),
        "start_translation_steps": chain.get("start_translation_steps"),
        "final_ast": final_ast_str,
        "final_matches_key": chain.get("final_matches_key"),
        "first_error_line": chain.get("first_error_line"),
        "ecf_used": chain.get("ecf_used", False),
        "needs_human_review": needs_human_review,
        "review_reasons": review_reasons,
        "steps": steps,
        "rubric": r.to_dict(),
        "breakdown": {
            "step_marks": step_marks_total,
            "method_marks": method_pts,
            "method_reason": method_reason,
            "final_answer_marks": final_pts,
            "final_reason": final_reason,
            "presentation_marks": pres_pts,
            "presentation_reason": pres_reason,
        },
        "total_awarded": total_awarded,
        "total_max": total_max,
        "overrides": [],
    }


def recompute_with_overrides(
    graded_script: Dict[str, Any],
    step_overrides: List[Dict[str, Any]],
    method_override: Optional[float] = None,
    final_override: Optional[float] = None,
    presentation_override: Optional[float] = None,
    evaluator_note: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Apply evaluator manual mark overrides on top of an AI-graded script
    and recompute totals live without erasing the original automated diagnosis.
    """
    updated = dict(graded_script)
    steps = [dict(s) for s in graded_script.get("steps", [])]
    override_by_line = {int(o["line_num"]): o for o in step_overrides}

    step_total = 0.0
    for st in steps:
        ln = int(st["line_num"])
        if ln in override_by_line:
            ov = override_by_line[ln]
            if "ai_marks_awarded" not in st:
                st["ai_marks_awarded"] = st.get("marks_awarded", 0.0)
            st["marks_awarded"] = round(float(ov["marks_awarded"]), 2)
            st["overridden"] = True
            st["evaluator_comment"] = str(ov.get("comment", "")).strip()
        step_total += float(st.get("marks_awarded", 0.0))

    rubric = graded_script.get("rubric", {})
    max_step = float(rubric.get("step_marks", 4.0))
    breakdown = dict(graded_script.get("breakdown", {}))
    breakdown["step_marks"] = round(min(max_step, step_total), 2)

    if method_override is not None:
        breakdown["method_marks"] = round(float(method_override), 2)
    if final_override is not None:
        breakdown["final_answer_marks"] = round(float(final_override), 2)
    if presentation_override is not None:
        breakdown["presentation_marks"] = round(float(presentation_override), 2)

    total = round(
        float(breakdown.get("step_marks", 0.0))
        + float(breakdown.get("method_marks", 0.0))
        + float(breakdown.get("final_answer_marks", 0.0))
        + float(breakdown.get("presentation_marks", 0.0)),
        2,
    )

    updated["steps"] = steps
    updated["breakdown"] = breakdown
    updated["total_awarded"] = total
    updated["overrides"] = step_overrides
    if evaluator_note is not None:
        updated["evaluator_note"] = evaluator_note
    updated["evaluator_confirmed"] = True
    return updated
