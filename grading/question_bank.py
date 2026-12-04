"""
grading/question_bank.py - Curated JSON Question Bank + Dynamic Random Generator.

All reference answer keys for both seeded and randomly generated questions
are computed dynamically using the sat_logic_validator engine.
"""

import json
import os
import random
import sys
import uuid
from typing import Any, Dict, List, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from argument_checker import apply_rules, is_valid
from expr_parser import And, Iff, Implies, Node, Not, Or, Var, parse
from normal_forms import get_clauses, to_cnf, to_dnf, verify_equivalence
from satisfiability import classify, dpll_solve, find_assignment
from simplifier import simplify
from truth_table import generate_table, get_variables

from grading.graders import count_operators
from grading.models import MAX_VARIABLES
from grading.schemes import DEFAULT_SECTION_BY_TYPE

BANK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "question_bank.json")

_VAR_POOL = ["p", "q", "r", "s", "t", "u", "w", "x", "y", "z"]


def load_question_bank() -> List[Dict[str, Any]]:
    """Load all seeded questions from grading/question_bank.json."""
    with open(BANK_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def filter_questions(
    questions: Optional[List[Dict[str, Any]]] = None,
    q_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    topic: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Filter questions by type, difficulty, and/or topic tag."""
    pool = questions if questions is not None else load_question_bank()
    out = []
    for q in pool:
        if q_type and q.get("type") != q_type:
            continue
        if difficulty and q.get("difficulty") != difficulty:
            continue
        if topic and topic not in q.get("topics", []):
            continue
        out.append(q)
    return out


def compute_question_metadata(q: Dict[str, Any]) -> Dict[str, Any]:
    """
    Attach live engine-computed UI metadata (e.g., truth-table dimensions/headers,
    variables, original operator count) without leaking answers to the exam screen.
    """
    enriched = dict(q)
    q_type = q["type"]
    if "section" not in enriched:
        enriched["section"] = DEFAULT_SECTION_BY_TYPE.get(q_type, "A")

    if q_type == "truth_table":
        expr = parse(q["expression"])
        tdata = generate_table(expr)
        vars_list = tdata["variables"]
        subs = [str(s) for s in tdata["subexpressions"]]
        fill_headers = subs + [str(expr)]
        enriched["table_meta"] = {
            "variables": vars_list,
            "fill_headers": fill_headers,
            "assignments": [r["assignment"] for r in tdata["rows"]],
            "num_rows": len(tdata["rows"]),
            "num_cols": len(fill_headers),
        }
    elif q_type in ("mcq_classify", "find_model", "normal_form", "simplify"):
        expr = parse(q["expression"])
        enriched["variables"] = get_variables(expr)
        enriched["operator_count"] = count_operators(expr)
    elif q_type == "equivalence":
        ea = parse(q["expr_a"])
        eb = parse(q["expr_b"])
        enriched["variables"] = sorted(set(get_variables(ea)) | set(get_variables(eb)))
    elif q_type in ("argument_validity", "proof"):
        ps = [parse(p) for p in q["premises"]]
        c = parse(q["conclusion"])
        all_v = set(get_variables(c))
        for p in ps:
            all_v |= set(get_variables(p))
        enriched["variables"] = sorted(all_v)

    return enriched


def compute_reference_answer(q: Dict[str, Any]) -> Dict[str, Any]:
    """Compute the authoritative answer key dynamically using the engine."""
    q_type = q["type"]
    if q_type == "mcq_classify":
        expr = parse(q["expression"])
        return {"classification": classify(expr)}
    if q_type == "truth_table":
        expr = parse(q["expression"])
        td = generate_table(expr)
        return {
            "headers": [str(s) for s in td["subexpressions"]] + [str(expr)],
            "rows": [list(r["subs"]) + [r["result"]] for r in td["rows"]],
        }
    if q_type == "equivalence":
        ea = parse(q["expr_a"])
        eb = parse(q["expr_b"])
        return {"equivalent": verify_equivalence(ea, eb)}
    if q_type == "argument_validity":
        ps = [parse(p) for p in q["premises"]]
        c = parse(q["conclusion"])
        vd = is_valid(ps, c)
        return {"is_valid": vd["is_valid"], "counterexample": vd["counterexample"]}
    if q_type == "find_model":
        expr = parse(q["expression"])
        return {"model": dpll_solve(expr) or find_assignment(expr)}
    if q_type == "normal_form":
        expr = parse(q["expression"])
        tf = q.get("target_form", "CNF").upper()
        nf = to_cnf(expr) if tf == "CNF" else to_dnf(expr)
        return {"normal_form": str(nf), "clauses": get_clauses(nf, tf)}
    if q_type == "simplify":
        expr = parse(q["expression"])
        steps = simplify(expr)
        return {"simplified": str(steps[-1][1]), "steps": [(r, str(e)) for r, e in steps]}
    if q_type == "proof":
        ps = [parse(p) for p in q["premises"]]
        c = parse(q["conclusion"])
        ok, steps = apply_rules(ps, c)
        return {"proof_found": ok, "steps": [str(s) for s in steps]}
    return {}


def get_demo_seed_paper() -> Dict[str, Any]:
    """
    Return a balanced 8-question Demo Seed Paper covering all 8 question types
    across Section A and Section B so the app is immediately meaningful on first run.
    """
    bank = load_question_bank()
    demo_ids = [
        "Q01",  # mcq_classify (easy)
        "Q09",  # truth_table (easy)
        "Q17",  # equivalence (easy)
        "Q33",  # find_model (easy)
        "Q25",  # argument_validity (easy)
        "Q41",  # normal_form CNF (easy)
        "Q49",  # simplify (easy)
        "Q57",  # proof (easy)
    ]
    by_id = {q["id"]: q for q in bank}
    selected = [by_id[qid] for qid in demo_ids if qid in by_id]
    if len(selected) < 8:
        selected = bank[:8]
    return {
        "id": "demo-seed-paper",
        "title": "Demo Seed Paper: Unit I Propositional Calculus Diagnostic",
        "scheme": "BOARD",
        "difficulty": "mixed",
        "duration_minutes": 20,
        "question_ids": [q["id"] for q in selected],
        "questions": [compute_question_metadata(q) for q in selected],
    }


# =============================================================================
# Random Formula & Question Generator (answer key computed by the engine)
# =============================================================================

def generate_random_formula(
    num_vars: int = 2,
    depth: int = 2,
    rng: Optional[random.Random] = None,
    allow_iff: bool = True,
) -> Node:
    """Build a random propositional AST with at most MAX_VARIABLES variables."""
    r = rng or random.Random()
    capped_vars = max(1, min(int(num_vars), MAX_VARIABLES))
    var_names = _VAR_POOL[:capped_vars]

    def _build(d: int) -> Node:
        if d <= 0:
            v = Var(r.choice(var_names))
            return Not(v) if r.random() < 0.3 else v

        op_choices = ["and", "or", "implies", "not"]
        if allow_iff:
            op_choices.append("iff")
        op = r.choice(op_choices)

        if op == "not":
            sub = _build(d - 1)
            return Not(sub)
        left = _build(d - 1)
        right = _build(r.randint(0, d - 1))
        if r.random() < 0.5:
            left, right = right, left
        if op == "and":
            return And(left, right)
        if op == "or":
            return Or(left, right)
        if op == "implies":
            return Implies(left, right)
        return Iff(left, right)

    # Ensure formula actually uses at least 2 distinct variables when num_vars >= 2
    for _ in range(15):
        node = _build(depth)
        if len(get_variables(node)) >= min(2, capped_vars):
            return node
    return _build(depth)


def generate_random_question(
    q_type: str = "mcq_classify",
    difficulty: str = "medium",
    num_vars: Optional[int] = None,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Dynamically generate a question of the requested type, size, and difficulty.
    Answer keys are computed by the sat_logic_validator engine (never hardcoded).
    """
    rng = random.Random(seed)
    diff = difficulty if difficulty in ("easy", "medium", "hard") else "medium"

    if num_vars is None:
        num_vars = {"easy": 2, "medium": 3, "hard": 3}[diff]
    num_vars = max(1, min(int(num_vars), MAX_VARIABLES))
    depth = {"easy": 1, "medium": 2, "hard": 3}[diff]

    qid = f"GEN-{uuid.uuid4().hex[:8].upper()}"
    section = DEFAULT_SECTION_BY_TYPE.get(q_type, "A")

    if q_type == "mcq_classify":
        expr = generate_random_formula(num_vars=num_vars, depth=depth, rng=rng)
        q = {
            "id": qid,
            "type": "mcq_classify",
            "difficulty": diff,
            "section": section,
            "topics": ["dpll", "equivalence"],
            "prompt": f"Classify the formula {expr} as a Tautology, Contradiction, or Contingency.",
            "expression": str(expr),
            "options": ["Tautology", "Contradiction", "Contingency"],
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "truth_table":
        tt_vars = min(num_vars, 3)  # Keep interactive grid practical (<= 8 rows)
        tt_depth = min(depth, 2)
        expr = generate_random_formula(num_vars=tt_vars, depth=tt_depth, rng=rng, allow_iff=(diff != "easy"))
        q = {
            "id": qid,
            "type": "truth_table",
            "difficulty": diff,
            "section": section,
            "topics": ["validity", "equivalence"],
            "prompt": f"Complete the truth table (including intermediate sub-expressions) for: {expr}",
            "expression": str(expr),
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "equivalence":
        expr_a = generate_random_formula(num_vars=num_vars, depth=depth, rng=rng)
        if rng.random() < 0.5:
            # Generate an equivalent transformation via CNF/DNF or implication rewrite
            expr_b = to_cnf(expr_a) if rng.random() < 0.5 else to_dnf(expr_a)
            if str(expr_b) == str(expr_a):
                expr_b = Not(Not(expr_a))
        else:
            expr_b = generate_random_formula(num_vars=num_vars, depth=depth, rng=rng)
        q = {
            "id": qid,
            "type": "equivalence",
            "difficulty": diff,
            "section": section,
            "topics": ["equivalence"],
            "prompt": f"Are the following two formulas logically equivalent? A: {expr_a}  and  B: {expr_b}",
            "expr_a": str(expr_a),
            "expr_b": str(expr_b),
            "options": ["Yes", "No"],
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "find_model":
        expr = None
        for _ in range(30):
            cand = generate_random_formula(num_vars=num_vars, depth=depth, rng=rng)
            if classify(cand) != "Contradiction":
                expr = cand
                break
        if expr is None:
            expr = Or(Var("p"), Var("q"))
        q = {
            "id": qid,
            "type": "find_model",
            "difficulty": diff,
            "section": section,
            "topics": ["dpll"],
            "prompt": f"Find a satisfying truth assignment (model) for: {expr}",
            "expression": str(expr),
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "normal_form":
        target_form = rng.choice(["CNF", "DNF"])
        expr = None
        for _ in range(20):
            cand = generate_random_formula(num_vars=num_vars, depth=max(1, depth), rng=rng)
            # Ensure formula has at least an implication, iff, or negation to convert
            if any(op in str(cand) for op in ("->", "<->", "~(")):
                expr = cand
                break
        if expr is None:
            expr = Implies(Var("p"), And(Var("q"), Var("r") if num_vars >= 3 else Var("p")))
        q = {
            "id": qid,
            "type": "normal_form",
            "difficulty": diff,
            "section": section,
            "topics": ["normal_forms"],
            "prompt": f"Convert the following formula to {target_form}: {expr}",
            "expression": str(expr),
            "target_form": target_form,
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "simplify":
        base = generate_random_formula(num_vars=min(num_vars, 3), depth=1, rng=rng, allow_iff=False)
        # Wrap with reducible algebraic structure so simplify() strictly reduces operators
        pattern = rng.choice(["double_neg", "demorgan", "idempotence", "implication_taut"])
        if pattern == "double_neg":
            expr = Not(Not(base))
        elif pattern == "demorgan":
            expr = Not(And(Not(Var("p")), Not(Var("q"))))
        elif pattern == "idempotence":
            expr = And(base, base)
        else:
            expr = Or(base, And(Var("p"), Not(Var("p"))))
        q = {
            "id": qid,
            "type": "simplify",
            "difficulty": diff,
            "section": section,
            "topics": ["equivalence", "normal_forms"],
            "prompt": f"Simplify the following formula to a logically equivalent formula with fewer operators: {expr}",
            "expression": str(expr),
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "argument_validity":
        vars_used = _VAR_POOL[:max(2, min(num_vars, 4))]
        a, b = Var(vars_used[0]), Var(vars_used[1])
        c = Var(vars_used[2]) if len(vars_used) >= 3 else Not(a)
        templates = [
            ([Implies(a, b), a], b),
            ([Implies(a, b), b], a),
            ([Implies(a, b), Not(b)], Not(a)),
            ([Implies(a, b), Not(a)], Not(b)),
            ([Or(a, b), Not(a)], b),
            ([Implies(a, b), Implies(b, c)], Implies(a, c)),
            ([Implies(a, b), Implies(b, c), a], c),
            ([Implies(a, b), Implies(c, b), Or(a, c)], b),
        ]
        prem_nodes, concl_node = rng.choice(templates)
        q = {
            "id": qid,
            "type": "argument_validity",
            "difficulty": diff,
            "section": section,
            "topics": ["validity", "deduction"],
            "prompt": "Determine whether the argument is Valid or Invalid. If Invalid, provide a counterexample row.",
            "premises": [str(p) for p in prem_nodes],
            "conclusion": str(concl_node),
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    if q_type == "proof":
        vars_used = _VAR_POOL[:max(2, min(num_vars, 4))]
        p, qv = Var(vars_used[0]), Var(vars_used[1])
        r = Var(vars_used[2]) if len(vars_used) >= 3 else Not(qv)
        s = Var(vars_used[3]) if len(vars_used) >= 4 else Var(vars_used[0])
        if diff == "easy":
            templates = [
                ([Implies(p, qv), p], qv),
                ([Implies(p, qv), Not(qv)], Not(p)),
                ([Or(p, qv), Not(p)], qv),
            ]
        elif diff == "medium":
            templates = [
                ([Implies(p, qv), Implies(qv, r), p], r),
                ([And(p, qv), Implies(qv, r)], r),
                ([Or(p, qv), Not(p), Implies(qv, r)], r),
            ]
        else:
            templates = [
                ([Implies(p, qv), Implies(qv, r), Not(r)], Not(p)),
                ([And(p, Not(Not(qv))), Implies(qv, r)], And(p, r)),
                ([Implies(p, qv), Implies(qv, r), Implies(r, s), p], s),
            ]
        prem_nodes, concl_node = rng.choice(templates)
        q = {
            "id": qid,
            "type": "proof",
            "difficulty": diff,
            "section": section,
            "topics": ["deduction", "validity"],
            "prompt": "Construct a formal proof using the 7 inference rules (Simplification, Double Negation, Modus Ponens, Modus Tollens, Hypothetical Syllogism, Disjunctive Syllogism, Conjunction).",
            "premises": [str(pr) for pr in prem_nodes],
            "conclusion": str(concl_node),
        }
        q["computed_key"] = compute_reference_answer(q)
        return compute_question_metadata(q)

    raise ValueError(f"Unsupported question type for generation: '{q_type}'")
