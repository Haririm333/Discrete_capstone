"""
stepcheck/step_checker.py - Core Step-by-Step Verification Engine.

Uses the sat_logic_validator engine:
  - Equivalence check: NOT(a <-> b) converted via to_cnf() and solved via dpll_solve().
    UNSAT => equivalent; SAT => counterexample model returned and evaluated on both sides.
  - Entailment check: (P1 & ... & Pn & ~C) converted via to_cnf() and solved via dpll_solve().
  - Chain check: evaluates student's working line-by-line with Error-Carried-Forward (ECF)
    support, producing verdicts VALID_JUSTIFIED, VALID_UNJUSTIFIED, INVALID, or UNPARSEABLE.
"""

import itertools
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from argument_checker import _is_negation_of, _make_negation
from expr_parser import And, Const, Iff, Implies, Node, Not, Or, ParseError, parse
from normal_forms import get_clauses, to_cnf
from satisfiability import dpll_solve
from truth_table import evaluate, format_bool, generate_table, get_variables

from stepcheck.error_classifier import classify_step_error
from stepcheck.rewrite_rules import compare_cited_law, identify_law
from stepcheck.set_translator import translate_boolean_expr, translate_set_expr

MAX_TRUTH_TABLE_VARS = 10


def safe_parse_step(
    text: Optional[str],
    question_type: str = "equivalence_proof",
) -> Tuple[Optional[Node], Optional[str], Optional[int], Optional[Dict[str, Any]]]:
    """
    Parse a step formula according to question type (propositional, set_identity, or boolean_algebra).
    Returns (ast_node, error_message, column_1_based, translation_info).
    """
    if text is None or not str(text).strip():
        return None, "Empty formula provided.", 1, None

    raw = str(text).strip()
    try:
        if question_type == "set_identity":
            tr = translate_set_expr(raw)
            return tr["ast"], None, None, tr
        if question_type == "boolean_algebra":
            tr = translate_boolean_expr(raw)
            return tr["ast"], None, None, tr
        node = parse(raw)
        return node, None, None, None
    except ParseError as exc:
        col = (exc.position + 1) if exc.position is not None else 1
        msg = f"Syntax error at column {col}: {exc.message}"
        return None, msg, col, None


def _complete_counterexample(ast_a: Node, ast_b: Node, raw_model: Dict[str, bool]) -> Dict[str, bool]:
    """Ensure every variable appearing in ast_a or ast_b is present in the counterexample."""
    all_vars = sorted(set(get_variables(ast_a)) | set(get_variables(ast_b)))
    model = dict(raw_model)
    for v in all_vars:
        if v not in model:
            model[v] = True
    return model


def check_equivalence_unsat(ast_a: Node, ast_b: Node) -> Dict[str, Any]:
    """
    Verify logical equivalence of ast_a and ast_b by checking unsatisfiability of:
        NOT(ast_a <-> ast_b)
    via normal_forms.to_cnf() + satisfiability.dpll_solve().

    Returns {
      'equivalent': bool,
      'cnf_negated_iff': str,
      'counterexample': Optional[Dict[str, bool]],
      'eval_a': Optional[bool],
      'eval_b': Optional[bool],
      'truth_table_evidence': Optional[Dict],
    }
    """
    diff_formula = Not(Iff(ast_a, ast_b))
    cnf_diff = to_cnf(diff_formula)
    model = dpll_solve(cnf_diff)

    all_vars = sorted(set(get_variables(ast_a)) | set(get_variables(ast_b)))

    if model is None:
        return {
            "equivalent": True,
            "cnf_negated_iff": str(cnf_diff),
            "counterexample": None,
            "eval_a": None,
            "eval_b": None,
            "truth_table_evidence": None,
        }

    ce = _complete_counterexample(ast_a, ast_b, model)
    eval_a = evaluate(ast_a, ce)
    eval_b = evaluate(ast_b, ce)

    # Guard against partial edge case where missing var fill happened to equalize
    if eval_a == eval_b and len(all_vars) <= MAX_TRUTH_TABLE_VARS:
        for tvs in itertools.product([True, False], repeat=len(all_vars)):
            cand = dict(zip(all_vars, tvs))
            ea, eb = evaluate(ast_a, cand), evaluate(ast_b, cand)
            if ea != eb:
                ce, eval_a, eval_b = cand, ea, eb
                break

    tt_evidence = None
    if len(all_vars) <= 4:
        rows = []
        for tvs in itertools.product([True, False], repeat=len(all_vars)):
            asgn = dict(zip(all_vars, tvs))
            ea = evaluate(ast_a, asgn)
            eb = evaluate(ast_b, asgn)
            rows.append({
                "assignment": asgn,
                "eval_before": format_bool(ea),
                "eval_after": format_bool(eb),
                "matches": ea == eb,
            })
        tt_evidence = {
            "variables": all_vars,
            "before_label": str(ast_a),
            "after_label": str(ast_b),
            "rows": rows,
        }
    elif len(all_vars) <= MAX_TRUTH_TABLE_VARS:
        tt_evidence = {
            "variables": all_vars,
            "before_label": str(ast_a),
            "after_label": str(ast_b),
            "rows": [{
                "assignment": ce,
                "eval_before": format_bool(eval_a),
                "eval_after": format_bool(eval_b),
                "matches": False,
            }],
        }

    return {
        "equivalent": False,
        "cnf_negated_iff": str(cnf_diff),
        "counterexample": ce,
        "eval_a": eval_a,
        "eval_b": eval_b,
        "truth_table_evidence": tt_evidence,
    }


def check_deduction_entailment(premises: List[Node], conclusion: Node) -> Dict[str, Any]:
    """
    Check semantic entailment (P1 & P2 & ... & Pn) |= conclusion
    iff (P1 & ... & Pn & ~conclusion) is UNSAT via to_cnf + dpll_solve.
    """
    if not premises:
        neg_entail = Not(conclusion)
    else:
        conj = premises[0]
        for p in premises[1:]:
            conj = And(conj, p)
        neg_entail = And(conj, Not(conclusion))

    cnf_neg = to_cnf(neg_entail)
    model = dpll_solve(cnf_neg)
    if model is None:
        return {"entails": True, "cnf": str(cnf_neg), "counterexample": None}

    all_vars = sorted(set(get_variables(conclusion)).union(*(get_variables(p) for p in premises)))
    ce = dict(model)
    for v in all_vars:
        if v not in ce:
            ce[v] = True
    return {
        "entails": False,
        "cnf": str(cnf_neg),
        "counterexample": ce,
        "premise_evals": {str(p): evaluate(p, ce) for p in premises},
        "conclusion_eval": evaluate(conclusion, ce),
    }


# =============================================================================
# Deduction Inference Rule Checker (for deduction_proof questions)
# =============================================================================

_DEDUCTION_RULE_ALIASES = {
    "premise": "Premise",
    "given": "Premise",
    "simplification": "Simplification",
    "simp": "Simplification",
    "double negation": "Double Negation",
    "dn": "Double Negation",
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


def _normalize_deduction_rule(rule_str: Optional[str]) -> Optional[str]:
    if not rule_str:
        return None
    cleaned = re.sub(r"[^a-z\s]", "", str(rule_str).strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    return _DEDUCTION_RULE_ALIASES.get(cleaned)


def _detect_deduction_rules(
    target: Node,
    cited_nodes: List[Node],
    premise_nodes: List[Node],
) -> List[str]:
    """Identify which of the 7 deduction rules (or Premise) justify `target` from `cited_nodes`."""
    detected: List[str] = []
    if not cited_nodes and any(target == p for p in premise_nodes):
        return ["Premise"]

    if len(cited_nodes) == 1:
        src = cited_nodes[0]
        if isinstance(src, And) and (target == src.left or target == src.right):
            detected.append("Simplification")
        if isinstance(src, Not) and isinstance(src.operand, Not) and target == src.operand.operand:
            detected.append("Double Negation")
    elif len(cited_nodes) == 2:
        a, b = cited_nodes
        for imp, ant in ((a, b), (b, a)):
            if isinstance(imp, Implies) and imp.left == ant and target == imp.right:
                detected.append("Modus Ponens")
                break
        for imp, neg_q in ((a, b), (b, a)):
            if isinstance(imp, Implies) and _is_negation_of(neg_q, imp.right):
                if target == _make_negation(imp.left) or target == Not(imp.left):
                    detected.append("Modus Tollens")
                    break
        for first, second in ((a, b), (b, a)):
            if isinstance(first, Implies) and isinstance(second, Implies):
                if first.right == second.left and target == Implies(first.left, second.right):
                    detected.append("Hypothetical Syllogism")
                    break
        for disj, neg in ((a, b), (b, a)):
            if isinstance(disj, Or):
                if (_is_negation_of(neg, disj.left) and target == disj.right) or (
                    _is_negation_of(neg, disj.right) and target == disj.left
                ):
                    detected.append("Disjunctive Syllogism")
                    break
        if target == And(a, b) or target == And(b, a):
            detected.append("Conjunction")

    return detected


def _parse_cited_list(raw: Any) -> List[int]:
    if raw is None:
        return []
    if isinstance(raw, list):
        out = []
        for x in raw:
            try:
                out.append(int(x))
            except (TypeError, ValueError):
                pass
        return out
    return [int(x) for x in re.findall(r"\d+", str(raw))]


def _check_deduction_chain(question: Dict[str, Any], student_lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    raw_premises = question.get("premises", [])
    premise_nodes = [parse(p) for p in raw_premises]
    concl_node = parse(question.get("conclusion", ""))

    # Seed line map with premises if student didn't start with Premise lines
    first_rule = _normalize_deduction_rule(student_lines[0].get("cited_law") or student_lines[0].get("rule")) if student_lines else None
    available_nodes: Dict[int, Node] = {}
    if first_rule != "Premise":
        for idx, pn in enumerate(premise_nodes, 1):
            available_nodes[idx] = pn

    steps_out: List[Dict[str, Any]] = []
    ecf_active = False
    first_error_line: Optional[int] = None
    last_valid_node: Optional[Node] = None

    for idx, line_obj in enumerate(student_lines, 1):
        line_num = int(line_obj.get("line_num") or idx)
        raw_formula = str(line_obj.get("formula", "")).strip()
        cited_rule_raw = line_obj.get("cited_law") or line_obj.get("rule") or ""
        cited_nums = _parse_cited_list(line_obj.get("cited_lines"))

        ast, parse_err, parse_col, _ = safe_parse_step(raw_formula, "deduction_proof")
        if ast is None:
            steps_out.append({
                "line_num": line_num,
                "formula": raw_formula,
                "cited_law": cited_rule_raw,
                "cited_lines": cited_nums,
                "verdict": "UNPARSEABLE",
                "detected_laws": [],
                "law_mismatch": False,
                "mismatch_note": parse_err,
                "parse_error_col": parse_col,
                "ecf_applied": ecf_active,
                "counterexample": None,
                "error_classification": None,
            })
            continue

        norm_cited = _normalize_deduction_rule(cited_rule_raw)
        if norm_cited == "Premise":
            is_prem = any(ast == p for p in premise_nodes)
            if is_prem:
                available_nodes[line_num] = ast
                last_valid_node = ast
                steps_out.append({
                    "line_num": line_num,
                    "formula": raw_formula,
                    "parsed_formula": str(ast),
                    "cited_law": cited_rule_raw,
                    "cited_lines": cited_nums,
                    "verdict": "VALID_JUSTIFIED",
                    "detected_laws": ["Premise"],
                    "law_mismatch": False,
                    "mismatch_note": "Valid premise.",
                    "ecf_applied": False,
                    "counterexample": None,
                    "error_classification": None,
                })
                continue

        # Check semantic entailment from all currently available preceding lines
        preceding_nodes = [n for ln, n in sorted(available_nodes.items()) if ln < line_num]
        ent = check_deduction_entailment(preceding_nodes, ast)

        if not ent["entails"]:
            if first_error_line is None:
                first_error_line = line_num
            ecf_active = True
            # Also accept this line into available_nodes under ECF for subsequent deduction steps
            available_nodes[line_num] = ast
            last_valid_node = ast
            steps_out.append({
                "line_num": line_num,
                "formula": raw_formula,
                "parsed_formula": str(ast),
                "cited_law": cited_rule_raw,
                "cited_lines": cited_nums,
                "verdict": "INVALID",
                "detected_laws": [],
                "law_mismatch": False,
                "mismatch_note": "Formula does not follow from preceding lines.",
                "ecf_applied": False,
                "counterexample": ent["counterexample"],
                "eval_details": {
                    "premises": ent.get("premise_evals"),
                    "line_eval": ent.get("conclusion_eval"),
                },
                "error_classification": {
                    "mistake_code": "invalid_inference",
                    "mistake_label": "Invalid inference step",
                    "suggested_correction": str(concl_node),
                    "explanation": f"Preceding lines can be True while '{ast}' is False under {ent['counterexample']}.",
                },
            })
            continue

        # Entails semantically: now check cited lines & rule
        valid_cited_nodes = [available_nodes[c] for c in cited_nums if c < line_num and c in available_nodes]
        detected = _detect_deduction_rules(ast, valid_cited_nodes, premise_nodes) if len(valid_cited_nodes) == len(cited_nums) else []
        if not cited_nums and preceding_nodes:
            # Try auto-detecting from any pair/single in preceding_nodes
            for p_node in preceding_nodes:
                detected.extend(_detect_deduction_rules(ast, [p_node], premise_nodes))
            for i in range(len(preceding_nodes)):
                for j in range(i + 1, len(preceding_nodes)):
                    detected.extend(_detect_deduction_rules(ast, [preceding_nodes[i], preceding_nodes[j]], premise_nodes))
            detected = list(dict.fromkeys(detected))

        available_nodes[line_num] = ast
        last_valid_node = ast

        if detected:
            mismatch = bool(cited_rule_raw.strip()) and (norm_cited not in detected)
            steps_out.append({
                "line_num": line_num,
                "formula": raw_formula,
                "parsed_formula": str(ast),
                "cited_law": cited_rule_raw,
                "cited_lines": cited_nums,
                "verdict": "VALID_JUSTIFIED",
                "detected_laws": detected,
                "law_mismatch": mismatch,
                "mismatch_note": (
                    f"Law mismatch: cited '{cited_rule_raw}', detected {', '.join(detected)}."
                    if mismatch
                    else f"Verified by {', '.join(detected)}."
                ),
                "ecf_applied": ecf_active,
                "counterexample": None,
                "error_classification": None,
            })
        else:
            steps_out.append({
                "line_num": line_num,
                "formula": raw_formula,
                "parsed_formula": str(ast),
                "cited_law": cited_rule_raw,
                "cited_lines": cited_nums,
                "verdict": "VALID_UNJUSTIFIED",
                "detected_laws": [],
                "law_mismatch": bool(cited_rule_raw.strip()),
                "mismatch_note": "Semantically entailed, but no single cited rule/lines explains this jump.",
                "ecf_applied": ecf_active,
                "counterexample": None,
                "error_classification": None,
            })

    final_matches_key = last_valid_node is not None and (
        last_valid_node == concl_node or check_equivalence_unsat(last_valid_node, concl_node)["equivalent"]
    )
    return {
        "steps": steps_out,
        "first_error_line": first_error_line,
        "ecf_used": ecf_active,
        "final_ast": str(last_valid_node) if last_valid_node is not None else None,
        "final_matches_key": final_matches_key,
    }


# =============================================================================
# Main Step Chain Checker
# =============================================================================

_GIVEN_LABELS = {"given", "lhs", "start", "starting expression", "original", "premise"}


def check_step_chain(question: Dict[str, Any], student_lines: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Walk a student's numbered working lines in order and verify every step.

    Supports question types:
      - equivalence_proof
      - simplification
      - normal_form_steps
      - set_identity
      - boolean_algebra
      - deduction_proof
    """
    q_type = question.get("type", "equivalence_proof")

    if q_type == "deduction_proof":
        return _check_deduction_chain(question, student_lines)

    start_raw = question.get("start_expr") or question.get("expression") or ""
    target_raw = question.get("answer_key") or question.get("target_expr") or ""

    start_ast, start_err, _, start_tr = safe_parse_step(start_raw, q_type)
    if start_ast is None:
        raise ValueError(f"Invalid question start expression '{start_raw}': {start_err}")

    target_ast: Optional[Node] = None
    if target_raw:
        target_ast, _, _, _ = safe_parse_step(target_raw, q_type)

    prev_ast: Node = start_ast
    last_parseable_ast: Optional[Node] = None
    ecf_active = False
    first_error_line: Optional[int] = None
    steps_out: List[Dict[str, Any]] = []

    for idx, line_obj in enumerate(student_lines, 1):
        line_num = int(line_obj.get("line_num") or idx)
        raw_formula = str(line_obj.get("formula", "")).strip()
        cited_law = str(line_obj.get("cited_law") or line_obj.get("law") or "").strip()

        curr_ast, parse_err, parse_col, tr_info = safe_parse_step(raw_formula, q_type)
        if curr_ast is None:
            steps_out.append({
                "line_num": line_num,
                "formula": raw_formula,
                "cited_law": cited_law,
                "verdict": "UNPARSEABLE",
                "detected_laws": [],
                "law_mismatch": False,
                "mismatch_note": parse_err,
                "parse_error_col": parse_col,
                "translation": None,
                "ecf_applied": ecf_active,
                "counterexample": None,
                "truth_table_evidence": None,
                "error_classification": None,
            })
            continue

        last_parseable_ast = curr_ast

        # Check if Line 1 restates the given starting expression
        if idx == 1 and curr_ast == start_ast and (not cited_law or cited_law.lower() in _GIVEN_LABELS):
            steps_out.append({
                "line_num": line_num,
                "formula": raw_formula,
                "parsed_formula": str(curr_ast),
                "cited_law": cited_law or "Given",
                "verdict": "VALID_JUSTIFIED",
                "detected_laws": ["Given"],
                "law_mismatch": False,
                "mismatch_note": "Starting expression restated.",
                "translation": tr_info["propositional"] if tr_info else None,
                "translation_steps": tr_info.get("translation_steps") if tr_info else None,
                "ecf_applied": False,
                "counterexample": None,
                "truth_table_evidence": None,
                "error_classification": None,
            })
            prev_ast = curr_ast
            continue

        # 1. Equivalence check via UNSAT of NOT(prev <-> curr)
        eq_res = check_equivalence_unsat(prev_ast, curr_ast)

        if not eq_res["equivalent"]:
            if first_error_line is None:
                first_error_line = line_num
            err_diag = classify_step_error(prev_ast, curr_ast, cited_law=cited_law)
            step_record = {
                "line_num": line_num,
                "formula": raw_formula,
                "parsed_formula": str(curr_ast),
                "compared_against": str(prev_ast),
                "cited_law": cited_law,
                "verdict": "INVALID",
                "detected_laws": [],
                "law_mismatch": False,
                "mismatch_note": f"Not equivalent to previous line '{prev_ast}'.",
                "translation": tr_info["propositional"] if tr_info else None,
                "translation_steps": tr_info.get("translation_steps") if tr_info else None,
                "ecf_applied": False,
                "counterexample": eq_res["counterexample"],
                "eval_before": eq_res["eval_a"],
                "eval_after": eq_res["eval_b"],
                "truth_table_evidence": eq_res["truth_table_evidence"],
                "error_classification": err_diag,
            }
            steps_out.append(step_record)
            # Activate Error-Carried-Forward: subsequent lines checked against curr_ast
            ecf_active = True
            prev_ast = curr_ast
            continue

        # 2. Equivalent! Identify single-step law transformation
        law_matches = identify_law(prev_ast, curr_ast)
        detected_laws = [m["law"] for m in law_matches]
        law_cmp = compare_cited_law(cited_law, detected_laws)

        if detected_laws:
            verdict = "VALID_JUSTIFIED"
        else:
            verdict = "VALID_UNJUSTIFIED"

        steps_out.append({
            "line_num": line_num,
            "formula": raw_formula,
            "parsed_formula": str(curr_ast),
            "compared_against": str(prev_ast),
            "cited_law": cited_law,
            "verdict": verdict,
            "detected_laws": detected_laws,
            "law_mismatch": law_cmp["mismatch"],
            "mismatch_note": law_cmp["note"],
            "translation": tr_info["propositional"] if tr_info else None,
            "translation_steps": tr_info.get("translation_steps") if tr_info else None,
            "ecf_applied": ecf_active,
            "counterexample": None,
            "truth_table_evidence": None,
            "error_classification": None,
        })
        prev_ast = curr_ast

    # Final answer equivalence check against official answer key
    final_matches_key = False
    if last_parseable_ast is not None and target_ast is not None:
        final_matches_key = check_equivalence_unsat(last_parseable_ast, target_ast)["equivalent"]

    return {
        "steps": steps_out,
        "start_ast": str(start_ast),
        "start_translation": start_tr["propositional"] if start_tr else None,
        "start_translation_steps": start_tr.get("translation_steps") if start_tr else None,
        "first_error_line": first_error_line,
        "ecf_used": ecf_active,
        "final_ast": str(last_parseable_ast) if last_parseable_ast is not None else None,
        "final_matches_key": final_matches_key,
    }
