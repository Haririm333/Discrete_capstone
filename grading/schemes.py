"""
grading/schemes.py - Configurable Exam Marking Schemes (NEET, JEE, SAT, BOARD, CUSTOM).

Implements authentic evaluation rules for:
  - NEET: +4 correct, -1 wrong, 0 unattempted
  - JEE: +4/-1 single-correct, +4/0 numerical, +1 per correct step / -2 if any wrong step (multi-select)
  - SAT: No negative marking; raw scores per section scaled 200-800 and 400-1600 total
         using a documented linear scale table
  - BOARD: Step-wise partial credit, no negative marking
  - CUSTOM: Teacher-configured marks and negative marking per question type
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from grading.models import GradeResult

# Default JEE category assignment per question type
DEFAULT_JEE_CATEGORY: Dict[str, str] = {
    "mcq_classify": "single_correct",
    "equivalence": "single_correct",
    "argument_validity": "single_correct",
    "find_model": "single_correct",
    "simplify": "single_correct",
    "normal_form": "numerical",     # +4 all right / 0 otherwise (no negative for typed NF)
    "truth_table": "numerical",     # +4 all cells right / 0 otherwise
    "proof": "multi_select",        # +1 per valid step (up to +4), -2 if any invalid line
}

# Section assignment for SAT two-section scoring (Section A: 200-800, Section B: 200-800)
DEFAULT_SECTION_BY_TYPE: Dict[str, str] = {
    "mcq_classify": "A",
    "truth_table": "A",
    "equivalence": "A",
    "find_model": "A",
    "normal_form": "B",
    "simplify": "B",
    "argument_validity": "B",
    "proof": "B",
}

SECTION_NAMES: Dict[str, str] = {
    "A": "Section A: Semantics, Truth Tables & SAT",
    "B": "Section B: Normal Forms, Equivalence & Deduction",
}

# Documented SAT Linear Scale Table (percentage of section raw max -> 200..800 in steps of 10)
# Formula: scaled = 200 + round((section_raw / section_max) * 60) * 10
SAT_SCALE_TABLE: List[Dict[str, Any]] = [
    {"percent_min": pct, "scaled_score": 200 + round((pct / 100.0) * 60) * 10}
    for pct in range(0, 105, 5)
]


@dataclass
class SchemeConfig:
    """Configuration for a marking scheme."""
    name: str  # "NEET", "JEE", "SAT", "BOARD", "CUSTOM"
    display_name: str
    description: str
    default_marks: float = 4.0
    marks_per_type: Dict[str, float] = field(default_factory=dict)
    negative_per_type: Dict[str, float] = field(default_factory=dict)
    allow_partial: bool = True

    def get_max_marks(self, q_type: str) -> float:
        return float(self.marks_per_type.get(q_type, self.default_marks))

    def get_negative_marks(self, q_type: str) -> float:
        return float(self.negative_per_type.get(q_type, 0.0))


BUILTIN_SCHEMES: Dict[str, SchemeConfig] = {
    "NEET": SchemeConfig(
        name="NEET",
        display_name="NEET Pattern (+4 / -1 / 0)",
        description="Award +4 for each correct answer, -1 for each wrong answer, and 0 for unattempted questions. Step-wise partial credit applies only when explicitly enabled on grid/proof items if partial; objective items give -1 on wrong.",
        default_marks=4.0,
        negative_per_type={t: 1.0 for t in DEFAULT_JEE_CATEGORY},
        allow_partial=False,
    ),
    "JEE": SchemeConfig(
        name="JEE",
        display_name="JEE Pattern (Single +4/-1, Numerical +4/0, Multi-Select +1/-2)",
        description="Single-correct types: +4 correct, -1 wrong. Numerical/grid types (truth_table, normal_form): +4 all correct, 0 wrong. Multi-select/proof: +1 per valid step (max +4 on completion), -2 if any wrong step is present.",
        default_marks=4.0,
        negative_per_type={
            "mcq_classify": 1.0,
            "equivalence": 1.0,
            "argument_validity": 1.0,
            "find_model": 1.0,
            "simplify": 1.0,
            "normal_form": 0.0,
            "truth_table": 0.0,
            "proof": 2.0,
        },
        allow_partial=True,
    ),
    "SAT": SchemeConfig(
        name="SAT",
        display_name="SAT Pattern (No Negative, 200-800/Section, 400-1600 Total)",
        description="No negative marking (0 for wrong or unattempted). Raw points across Section A and Section B are linearly scaled to 200-800 per section (400-1600 total).",
        default_marks=1.0,
        negative_per_type={t: 0.0 for t in DEFAULT_JEE_CATEGORY},
        allow_partial=True,
    ),
    "BOARD": SchemeConfig(
        name="BOARD",
        display_name="BOARD Pattern (Step-Wise Partial Credit)",
        description="Awards step-wise partial credit for truth-table cells, normal-form structure/equivalence, simplification, and valid deduction steps. No negative marking.",
        default_marks=4.0,
        marks_per_type={
            "mcq_classify": 1.0,
            "equivalence": 2.0,
            "find_model": 2.0,
            "argument_validity": 3.0,
            "simplify": 3.0,
            "normal_form": 4.0,
            "truth_table": 4.0,
            "proof": 5.0,
        },
        negative_per_type={t: 0.0 for t in DEFAULT_JEE_CATEGORY},
        allow_partial=True,
    ),
}


def get_scheme(scheme_name: str, custom_config: Optional[Dict[str, Any]] = None) -> SchemeConfig:
    """Return a SchemeConfig by name (or build a CUSTOM SchemeConfig from teacher settings)."""
    key = scheme_name.strip().upper()
    if key == "CUSTOM":
        cfg = custom_config or {}
        default_m = float(cfg.get("default_marks", 4.0))
        marks_pt = {k: float(v) for k, v in cfg.get("marks_per_type", {}).items()}
        neg_pt = {k: float(v) for k, v in cfg.get("negative_per_type", {}).items()}
        allow_p = bool(cfg.get("allow_partial", True))
        return SchemeConfig(
            name="CUSTOM",
            display_name="CUSTOM Teacher Scheme",
            description="Teacher-configured marks and negative marking per question type.",
            default_marks=default_m,
            marks_per_type=marks_pt,
            negative_per_type=neg_pt,
            allow_partial=allow_p,
        )
    if key not in BUILTIN_SCHEMES:
        raise ValueError(f"Unknown marking scheme '{scheme_name}'. Choose from NEET, JEE, SAT, BOARD, CUSTOM.")
    return BUILTIN_SCHEMES[key]


def list_schemes() -> List[Dict[str, Any]]:
    """Return metadata for all built-in schemes plus CUSTOM template."""
    out = []
    for key in ("NEET", "JEE", "SAT", "BOARD"):
        s = BUILTIN_SCHEMES[key]
        out.append({
            "name": s.name,
            "display_name": s.display_name,
            "description": s.description,
            "default_marks": s.default_marks,
            "marks_per_type": s.marks_per_type,
            "negative_per_type": s.negative_per_type,
            "allow_partial": s.allow_partial,
            "sat_scale_table": SAT_SCALE_TABLE if key == "SAT" else None,
        })
    out.append({
        "name": "CUSTOM",
        "display_name": "CUSTOM Teacher Scheme",
        "description": "Configure marks per question type, negative marking, and partial credit.",
        "default_marks": 4.0,
        "marks_per_type": {t: 4.0 for t in DEFAULT_JEE_CATEGORY},
        "negative_per_type": {t: 0.0 for t in DEFAULT_JEE_CATEGORY},
        "allow_partial": True,
        "sat_scale_table": None,
    })
    return out


def scale_sat_section(raw_score: float, max_raw: float) -> int:
    """
    Scale a section raw score linearly into [200, 800] in increments of 10.
    If max_raw <= 0, returns 200.
    """
    if max_raw <= 0:
        return 200
    ratio = max(0.0, min(1.0, raw_score / max_raw))
    scaled = 200 + round(ratio * 60) * 10
    return max(200, min(800, int(scaled)))


def apply_scheme_to_question(
    scheme: SchemeConfig,
    question: Dict[str, Any],
    base_result: GradeResult,
) -> GradeResult:
    """
    Transform a raw GradeResult (produced at scheme's max_marks for that question)
    according to the rules of NEET, JEE, SAT, BOARD, or CUSTOM.
    """
    q_type = question.get("type", "mcq_classify")
    max_m = base_result.marks_max
    verdict = base_result.verdict
    details = dict(base_result.details)
    details["raw_grader_marks"] = base_result.marks_awarded

    # Unattempted or engine limit always gets 0 under all schemes
    if verdict in ("unattempted", "limit_exceeded"):
        return GradeResult(0.0, max_m, verdict, base_result.explanation, details)

    if scheme.name == "NEET":
        if verdict == "correct":
            return GradeResult(max_m, max_m, "correct", base_result.explanation, details)
        # Wrong or incomplete/syntax error gets -1
        neg = scheme.get_negative_marks(q_type)
        return GradeResult(
            -neg,
            max_m,
            "incorrect" if verdict == "partial" else verdict,
            f"{base_result.explanation} [NEET: -{neg:g} negative marking applied]",
            details,
        )

    if scheme.name == "JEE":
        jee_cat = question.get("jee_category") or DEFAULT_JEE_CATEGORY.get(q_type, "single_correct")
        details["jee_category"] = jee_cat

        if jee_cat == "single_correct":
            if verdict == "correct":
                return GradeResult(max_m, max_m, "correct", base_result.explanation, details)
            neg = scheme.get_negative_marks(q_type)
            return GradeResult(
                -neg,
                max_m,
                "incorrect" if verdict == "partial" else verdict,
                f"{base_result.explanation} [JEE Single-Correct: -{neg:g} negative marking applied]",
                details,
            )

        if jee_cat == "numerical":
            # +4 for full match, 0 for wrong/partial (no negative marking)
            if verdict == "correct":
                return GradeResult(max_m, max_m, "correct", base_result.explanation, details)
            return GradeResult(
                0.0,
                max_m,
                "incorrect" if verdict == "partial" else verdict,
                f"{base_result.explanation} [JEE Numerical: 0 marks (requires exact full solution; no negative marking)]",
                details,
            )

        if jee_cat == "multi_select":
            # +1 per valid step/option, -2 if any wrong step/option chosen
            if q_type == "proof":
                invalid_cnt = int(details.get("invalid_lines", 0))
                valid_cnt = int(details.get("valid_derived_steps", 0))
                concl_ok = bool(details.get("conclusion_reached", False))

                if verdict == "syntax_error" or invalid_cnt > 0:
                    return GradeResult(
                        -2.0,
                        max_m,
                        "incorrect",
                        f"{base_result.explanation} [JEE Multi-Select: -2 due to invalid step/syntax error]",
                        details,
                    )
                if concl_ok:
                    return GradeResult(max_m, max_m, "correct", base_result.explanation, details)
                partial_pts = min(max_m, float(valid_cnt))
                return GradeResult(
                    partial_pts,
                    max_m,
                    "partial" if partial_pts > 0 else "incorrect",
                    f"{base_result.explanation} [JEE Multi-Select: +{partial_pts:g} (+1 per valid step)]",
                    details,
                )
            else:
                # Generic multi-select option scoring if num_correct/num_wrong provided
                wrong_opts = int(details.get("wrong_options", 0))
                correct_opts = int(details.get("correct_options", 0))
                if verdict == "correct":
                    return GradeResult(max_m, max_m, "correct", base_result.explanation, details)
                if wrong_opts > 0 or verdict in ("incorrect", "syntax_error"):
                    return GradeResult(-2.0, max_m, "incorrect", f"{base_result.explanation} [JEE Multi-Select: -2]", details)
                pts = min(max_m, float(correct_opts))
                return GradeResult(pts, max_m, "partial", f"{base_result.explanation} [JEE Multi-Select: +{pts:g}]", details)

    if scheme.name == "SAT":
        # No negative marking; keep full or partial positive marks
        return GradeResult(
            max(0.0, base_result.marks_awarded),
            max_m,
            verdict,
            base_result.explanation,
            details,
        )

    if scheme.name == "BOARD":
        # Full step-wise partial credit, no negative marking
        return GradeResult(
            max(0.0, base_result.marks_awarded),
            max_m,
            verdict,
            base_result.explanation,
            details,
        )

    # CUSTOM scheme
    if verdict == "correct":
        return GradeResult(max_m, max_m, "correct", base_result.explanation, details)
    if verdict == "partial" and scheme.allow_partial:
        return GradeResult(base_result.marks_awarded, max_m, "partial", base_result.explanation, details)
    neg = scheme.get_negative_marks(q_type)
    return GradeResult(
        -neg,
        max_m,
        "incorrect" if verdict == "partial" else verdict,
        (
            f"{base_result.explanation} [CUSTOM: -{neg:g}]"
            if neg > 0
            else base_result.explanation
        ),
        details,
    )


def compute_exam_score(
    scheme: SchemeConfig,
    question_results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Aggregate per-question results into exam-level analytics:
      - total_score, max_score, percentage
      - accuracy, attempt_rate, attempted_count, correct_count, wrong_count
      - section_scores (A, B)
      - topic_stats (bar chart breakdown)
      - sat_scaled (when scheme.name == "SAT": section_a 200-800, section_b 200-800, total 400-1600)
    """
    total_score = 0.0
    max_score = 0.0
    attempted = 0
    correct = 0
    partial = 0
    wrong = 0
    total_time = 0.0

    sections: Dict[str, Dict[str, Any]] = {}
    topics: Dict[str, Dict[str, Any]] = {}

    for item in question_results:
        q = item["question"]
        res: GradeResult = item["result"]
        time_sec = float(item.get("time_spent_sec", 0.0))
        total_time += time_sec

        total_score += res.marks_awarded
        max_score += res.marks_max

        if res.verdict != "unattempted":
            attempted += 1
        if res.verdict == "correct":
            correct += 1
        elif res.verdict == "partial":
            partial += 1
        elif res.verdict in ("incorrect", "syntax_error"):
            wrong += 1

        sec = q.get("section") or DEFAULT_SECTION_BY_TYPE.get(q.get("type", ""), "A")
        if sec not in sections:
            sections[sec] = {
                "section": sec,
                "name": SECTION_NAMES.get(sec, f"Section {sec}"),
                "score": 0.0,
                "max_score": 0.0,
                "correct": 0,
                "total": 0,
            }
        sections[sec]["score"] += res.marks_awarded
        sections[sec]["max_score"] += res.marks_max
        sections[sec]["total"] += 1
        if res.verdict == "correct":
            sections[sec]["correct"] += 1

        tags = q.get("topics") or [q.get("topic", "propositional_logic")]
        for tag in tags:
            if tag not in topics:
                topics[tag] = {
                    "topic": tag,
                    "score": 0.0,
                    "max_score": 0.0,
                    "correct": 0,
                    "attempted": 0,
                    "total": 0,
                }
            topics[tag]["score"] += res.marks_awarded
            topics[tag]["max_score"] += res.marks_max
            topics[tag]["total"] += 1
            if res.verdict != "unattempted":
                topics[tag]["attempted"] += 1
            if res.verdict == "correct":
                topics[tag]["correct"] += 1

    num_q = len(question_results)
    accuracy = round((correct / attempted) * 100.0, 2) if attempted > 0 else 0.0
    attempt_rate = round((attempted / num_q) * 100.0, 2) if num_q > 0 else 0.0
    avg_time = round(total_time / num_q, 2) if num_q > 0 else 0.0
    pct = round((total_score / max_score) * 100.0, 2) if max_score > 0 else 0.0

    # Round section & topic summaries
    section_list = []
    for sec_key in sorted(sections.keys()):
        s_data = sections[sec_key]
        s_data["score"] = round(s_data["score"], 2)
        s_data["max_score"] = round(s_data["max_score"], 2)
        section_list.append(s_data)

    topic_list = []
    for t_key in sorted(topics.keys()):
        t_data = topics[t_key]
        t_data["score"] = round(t_data["score"], 2)
        t_data["max_score"] = round(t_data["max_score"], 2)
        t_data["accuracy"] = round((t_data["correct"] / t_data["total"]) * 100.0, 2) if t_data["total"] > 0 else 0.0
        topic_list.append(t_data)

    sat_scaled = None
    if scheme.name == "SAT":
        sec_a = sections.get("A", {"score": 0.0, "max_score": 0.0})
        sec_b = sections.get("B", {"score": 0.0, "max_score": 0.0})
        scaled_a = scale_sat_section(sec_a["score"], sec_a["max_score"])
        scaled_b = scale_sat_section(sec_b["score"], sec_b["max_score"])
        sat_scaled = {
            "section_a_scaled": scaled_a,
            "section_b_scaled": scaled_b,
            "total_scaled": scaled_a + scaled_b,
            "scale_range_section": "200-800",
            "scale_range_total": "400-1600",
            "scale_table": SAT_SCALE_TABLE,
        }

    return {
        "scheme": scheme.name,
        "total_score": round(total_score, 2),
        "max_score": round(max_score, 2),
        "percentage": pct,
        "total_questions": num_q,
        "attempted": attempted,
        "correct": correct,
        "partial": partial,
        "wrong": wrong,
        "unattempted": num_q - attempted,
        "accuracy": accuracy,
        "attempt_rate": attempt_rate,
        "total_time_sec": round(total_time, 2),
        "avg_time_per_question_sec": avg_time,
        "section_scores": section_list,
        "topic_stats": topic_list,
        "sat_scaled": sat_scaled,
    }
