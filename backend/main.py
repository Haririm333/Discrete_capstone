"""
backend/main.py - FastAPI Application for StepCheck.
"""

import csv
import io
import json
import os
import re
import sys
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from argument_checker import apply_rules
from normal_forms import to_cnf, to_dnf
from simplifier import simplify
from truth_table import generate_table

from stepcheck.marking import RubricConfig, grade_script, recompute_with_overrides
from stepcheck.rewrite_rules import list_supported_laws
from stepcheck.step_checker import safe_parse_step

from backend.database import QuestionModel, ScriptModel, SessionLocal, get_db, init_db
from backend.pdf_export import generate_student_feedback_pdf
from backend.schemas import (
    AutoKeyRequest,
    BatchScriptsRequest,
    OverrideMarksRequest,
    QuestionCreateRequest,
    ScriptGradeRequest,
)

SAMPLES_PATH = os.path.join(PROJECT_ROOT, "samples", "stepcheck_samples.json")


def seed_samples_if_missing() -> None:
    """Load samples/stepcheck_samples.json automatically as seed data on first run."""
    init_db()
    if not os.path.exists(SAMPLES_PATH):
        return

    db = SessionLocal()
    try:
        has_q = db.query(QuestionModel).first()
        has_s = db.query(ScriptModel).first()
        if has_q is not None and has_s is not None:
            return

        with open(SAMPLES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        q_map: Dict[str, Dict[str, Any]] = {}
        for q in data.get("questions", []):
            q_map[q["id"]] = q
            if db.query(QuestionModel).filter(QuestionModel.id == q["id"]).first() is None:
                db.add(
                    QuestionModel(
                        id=q["id"],
                        title=q["title"],
                        type=q["type"],
                        prompt=q["prompt"],
                        start_expr=q.get("start_expr"),
                        answer_key=q.get("answer_key"),
                        target_form=q.get("target_form"),
                        premises_json=json.dumps(q["premises"]) if q.get("premises") is not None else None,
                        conclusion=q.get("conclusion"),
                        rubric_json=json.dumps(q.get("rubric", RubricConfig().to_dict())),
                    )
                )
        db.commit()

        for sc in data.get("scripts", []):
            if db.query(ScriptModel).filter(ScriptModel.id == sc["id"]).first() is not None:
                continue
            q = q_map.get(sc["question_id"])
            if not q:
                continue
            grading = grade_script(q, sc.get("lines", []), truth_table_grid=sc.get("truth_table_grid"))
            db.add(
                ScriptModel(
                    id=sc["id"],
                    student_id=sc["student_id"],
                    student_name=sc["student_name"],
                    question_id=sc["question_id"],
                    lines_json=json.dumps(sc.get("lines", [])),
                    truth_table_json=json.dumps(sc["truth_table_grid"]) if sc.get("truth_table_grid") else None,
                    grading_json=json.dumps(grading),
                    evaluator_confirmed=False,
                )
            )
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    seed_samples_if_missing()
    yield


app = FastAPI(
    title="StepCheck API",
    description="Automated Step-by-Step Mathematics Exam Evaluator built on sat_logic_validator.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _auto_compute_answer_key(
    q_type: str,
    start_expr: Optional[str],
    target_form: Optional[str],
    premises: Optional[List[str]],
    conclusion: Optional[str],
) -> Dict[str, Any]:
    """Compute reference answer key dynamically using the sat_logic_validator engine."""
    if q_type == "deduction_proof":
        if not premises or not conclusion:
            return {"answer_key": conclusion or "", "details": []}
        p_nodes = []
        for p in premises:
            n, err, _, _ = safe_parse_step(p, "deduction_proof")
            if n is None:
                raise HTTPException(status_code=400, detail=f"Premise parse error: {err}")
            p_nodes.append(n)
        c_node, cerr, _, _ = safe_parse_step(conclusion, "deduction_proof")
        if c_node is None:
            raise HTTPException(status_code=400, detail=f"Conclusion parse error: {cerr}")
        ok, steps = apply_rules(p_nodes, c_node)
        return {"answer_key": str(c_node), "proof_found": ok, "reference_steps": [str(s) for s in steps]}

    if not start_expr:
        return {"answer_key": ""}

    ast, err, _, tr = safe_parse_step(start_expr, q_type)
    if ast is None:
        raise HTTPException(status_code=400, detail=f"Start expression error: {err}")

    if q_type == "normal_form_steps":
        tf = (target_form or "CNF").upper()
        nf = to_cnf(ast) if tf == "CNF" else to_dnf(ast)
        return {"answer_key": str(nf), "target_form": tf}

    if q_type in ("simplification", "equivalence_proof", "set_identity", "boolean_algebra"):
        steps = simplify(ast)
        final_node = steps[-1][1] if steps else ast
        return {
            "answer_key": str(final_node),
            "reference_steps": [(r, str(e)) for r, e in steps],
            "translation": tr["propositional"] if tr else None,
        }

    if q_type == "truth_table":
        tdata = generate_table(ast)
        if tdata.get("error"):
            raise HTTPException(status_code=400, detail=tdata["error"])
        return {
            "answer_key": f"{len(tdata['rows'])} rows",
            "variables": tdata["variables"],
            "headers": [str(s) for s in tdata["subexpressions"]] + [str(ast)],
        }

    return {"answer_key": str(ast)}


def _parse_raw_lines_text(raw_text: str) -> List[Dict[str, Any]]:
    """
    Parse multiline student working into step dicts.
    Accepts formats:
      1. ~(~p | q) | Implication Elimination
      ~(~p) & ~q | De Morgan
      p -> r | Hypothetical Syllogism | 1, 2
    """
    out: List[Dict[str, Any]] = []
    for idx, raw_line in enumerate(raw_text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        explicit_num = idx
        m = re.match(r"^(?:step\s+)?(\d+)\s*[.:)]\s*(.+)$", line, flags=re.IGNORECASE)
        if m:
            explicit_num = int(m.group(1))
            line = m.group(2).strip()

        # Split carefully from right if ';' or '||' or '|' used as law delimiter
        # Note formulas use '|' for OR; use '//' or '::' or last '|' when followed by words
        formula_str = line
        cited_law = ""
        cited_lines: List[int] = []

        if "::" in line:
            parts = [p.strip() for p in line.split("::")]
            formula_str = parts[0]
            cited_law = parts[1] if len(parts) > 1 else ""
            if len(parts) > 2:
                cited_lines = [int(x) for x in re.findall(r"\d+", parts[2])]
        elif "|" in line:
            # Check trailing '| Law' or '| Rule | 1, 2' where law does not look like an operator expression
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3 and re.match(r"^[\d,\s-]+$", parts[-1]) and re.search(r"[A-Za-z]{2,}", parts[-2]):
                formula_str = " | ".join(parts[:-2])
                cited_law = parts[-2]
                cited_lines = [int(x) for x in re.findall(r"\d+", parts[-1])]
            elif len(parts) >= 2 and re.match(r"^[A-Za-z][A-Za-z\s'\-]{2,}$", parts[-1]):
                formula_str = " | ".join(parts[:-1])
                cited_law = parts[-1]

        out.append({
            "line_num": explicit_num,
            "formula": formula_str.strip(),
            "cited_law": cited_law.strip(),
            "cited_lines": cited_lines,
        })
    return out


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "service": "StepCheck", "max_truth_table_vars": 10}


@app.get("/api/laws")
def api_list_laws() -> Dict[str, Any]:
    return {
        "rewrite_laws": list_supported_laws(),
        "deduction_rules": [
            "Premise",
            "Simplification",
            "Double Negation",
            "Modus Ponens",
            "Modus Tollens",
            "Hypothetical Syllogism",
            "Disjunctive Syllogism",
            "Conjunction",
        ],
    }


@app.get("/api/questions")
def api_list_questions(db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    qs = db.query(QuestionModel).order_by(QuestionModel.created_at.asc()).all()
    items = []
    for q in qs:
        qd = q.to_dict()
        if qd["type"] == "truth_table" and qd.get("start_expr"):
            ast, _, _, _ = safe_parse_step(qd["start_expr"], "equivalence_proof")
            if ast is not None:
                tdata = generate_table(ast)
                if not tdata.get("error"):
                    qd["table_meta"] = {
                        "variables": tdata["variables"],
                        "fill_headers": [str(s) for s in tdata["subexpressions"]] + [str(ast)],
                        "assignments": [r["assignment"] for r in tdata["rows"]],
                    }
        items.append(qd)
    return {"count": len(items), "questions": items}


@app.post("/api/questions/autokey")
def api_autokey(req: AutoKeyRequest) -> Dict[str, Any]:
    return _auto_compute_answer_key(req.type, req.start_expr, req.target_form, req.premises, req.conclusion)


@app.post("/api/questions")
def api_create_question(req: QuestionCreateRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    init_db()
    qid = req.id or f"Q_{uuid.uuid4().hex[:6].upper()}"
    answer_key = req.answer_key
    if (not answer_key or not answer_key.strip()) and req.auto_compute_key:
        computed = _auto_compute_answer_key(req.type, req.start_expr, req.target_form, req.premises, req.conclusion)
        answer_key = computed.get("answer_key", "")

    model = QuestionModel(
        id=qid,
        title=req.title,
        type=req.type,
        prompt=req.prompt,
        start_expr=req.start_expr,
        answer_key=answer_key,
        target_form=req.target_form,
        premises_json=json.dumps(req.premises) if req.premises is not None else None,
        conclusion=req.conclusion,
        rubric_json=json.dumps(req.rubric.model_dump()),
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model.to_dict()


@app.get("/api/scripts")
def api_list_scripts(question_id: Optional[str] = None, db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    query = db.query(ScriptModel)
    if question_id:
        query = query.filter(ScriptModel.question_id == question_id)
    scripts = query.order_by(ScriptModel.created_at.asc()).all()
    return {"count": len(scripts), "scripts": [s.to_dict() for s in scripts]}


@app.get("/api/scripts/{script_id}")
def api_get_script(script_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    sc = db.query(ScriptModel).filter(ScriptModel.id == script_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail=f"Script '{script_id}' not found.")
    q = db.query(QuestionModel).filter(QuestionModel.id == sc.question_id).first()
    out = sc.to_dict()
    out["question"] = q.to_dict() if q else None
    return out


def _grade_and_save_script(req: ScriptGradeRequest, db: Session) -> Dict[str, Any]:
    q_model = db.query(QuestionModel).filter(QuestionModel.id == req.question_id).first()
    if not q_model:
        raise HTTPException(status_code=404, detail=f"Question '{req.question_id}' not found.")
    q_dict = q_model.to_dict()

    if req.lines:
        lines_list = [l.model_dump() for l in req.lines]
    elif req.raw_text:
        lines_list = _parse_raw_lines_text(req.raw_text)
    else:
        lines_list = []

    grading = grade_script(q_dict, lines_list, truth_table_grid=req.truth_table_grid)
    sid = req.id or f"SCR-{uuid.uuid4().hex[:8].upper()}"

    existing = db.query(ScriptModel).filter(ScriptModel.id == sid).first()
    if existing:
        existing.student_id = req.student_id
        existing.student_name = req.student_name
        existing.question_id = req.question_id
        existing.lines_json = json.dumps(lines_list)
        existing.truth_table_json = json.dumps(req.truth_table_grid) if req.truth_table_grid else None
        existing.grading_json = json.dumps(grading)
        existing.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        out = existing.to_dict()
    else:
        sc = ScriptModel(
            id=sid,
            student_id=req.student_id,
            student_name=req.student_name,
            question_id=req.question_id,
            lines_json=json.dumps(lines_list),
            truth_table_json=json.dumps(req.truth_table_grid) if req.truth_table_grid else None,
            grading_json=json.dumps(grading),
            evaluator_confirmed=False,
        )
        db.add(sc)
        db.commit()
        db.refresh(sc)
        out = sc.to_dict()

    out["question"] = q_dict
    return out


@app.post("/api/scripts/grade")
def api_grade_single_script(req: ScriptGradeRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    return _grade_and_save_script(req, db)


@app.post("/api/scripts/batch")
def api_grade_batch_scripts(req: BatchScriptsRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    results: List[Dict[str, Any]] = []

    if req.scripts:
        for sc_req in req.scripts:
            results.append(_grade_and_save_script(sc_req, db))
    elif req.csv_text:
        reader = csv.DictReader(io.StringIO(req.csv_text.strip()))
        for idx, row in enumerate(reader, 1):
            qid = (row.get("question_id") or req.question_id or "").strip()
            if not qid:
                raise HTTPException(status_code=400, detail=f"Row {idx} missing question_id.")
            raw_lines = (row.get("lines_text") or row.get("working") or "").replace(";;", "\n")
            sc_req = ScriptGradeRequest(
                student_id=(row.get("student_id") or f"STU-{idx:03d}").strip(),
                student_name=(row.get("student_name") or f"Student {idx}").strip(),
                question_id=qid,
                raw_text=raw_lines,
            )
            results.append(_grade_and_save_script(sc_req, db))
    else:
        raise HTTPException(status_code=400, detail="Provide either 'scripts' list or 'csv_text'.")

    return {"count": len(results), "scripts": results}


@app.post("/api/scripts/{script_id}/override")
def api_override_script(script_id: str, req: OverrideMarksRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    sc = db.query(ScriptModel).filter(ScriptModel.id == script_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail=f"Script '{script_id}' not found.")

    current_grading = json.loads(sc.grading_json)
    updated_grading = recompute_with_overrides(
        current_grading,
        [ov.model_dump() for ov in req.step_overrides],
        method_override=req.method_override,
        final_override=req.final_override,
        presentation_override=req.presentation_override,
        evaluator_note=req.evaluator_note,
    )
    sc.grading_json = json.dumps(updated_grading)
    sc.evaluator_confirmed = True
    sc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sc)

    q = db.query(QuestionModel).filter(QuestionModel.id == sc.question_id).first()
    out = sc.to_dict()
    out["question"] = q.to_dict() if q else None
    return out


@app.get("/api/dashboard")
def api_class_dashboard(minutes_per_script: float = 4.0, db: Session = Depends(get_db)) -> Dict[str, Any]:
    seed_samples_if_missing()
    questions = {q.id: q.to_dict() for q in db.query(QuestionModel).all()}
    scripts = [s.to_dict() for s in db.query(ScriptModel).all()]

    buckets = {"0-20%": 0, "20-40%": 0, "40-60%": 0, "60-80%": 0, "80-100%": 0}
    per_q: Dict[str, Dict[str, Any]] = {}
    failing_steps_counter: Counter = Counter()
    mistake_counter: Counter = Counter()
    needs_review_count = 0
    confirmed_count = 0
    ecf_count = 0

    for sc in scripts:
        g = sc["grading"]
        qid = sc["question_id"]
        awarded = float(g.get("total_awarded", 0.0))
        max_m = float(g.get("total_max", 1.0)) or 1.0
        pct = (awarded / max_m) * 100.0

        if pct < 20:
            buckets["0-20%"] += 1
        elif pct < 40:
            buckets["20-40%"] += 1
        elif pct < 60:
            buckets["40-60%"] += 1
        elif pct < 80:
            buckets["60-80%"] += 1
        else:
            buckets["80-100%"] += 1

        if g.get("needs_human_review"):
            needs_review_count += 1
        if sc.get("evaluator_confirmed"):
            confirmed_count += 1
        if g.get("ecf_used"):
            ecf_count += 1

        if qid not in per_q:
            q_info = questions.get(qid, {})
            per_q[qid] = {
                "question_id": qid,
                "title": q_info.get("title", qid),
                "type": q_info.get("type", ""),
                "scripts_count": 0,
                "total_awarded_sum": 0.0,
                "total_max_sum": 0.0,
            }
        per_q[qid]["scripts_count"] += 1
        per_q[qid]["total_awarded_sum"] += awarded
        per_q[qid]["total_max_sum"] += max_m

        for st in g.get("steps", []):
            if st.get("verdict") in ("INVALID", "UNPARSEABLE"):
                failing_steps_counter[f"{qid} Line {st.get('line_num')}"] += 1
                err_cls = st.get("error_classification")
                if err_cls and err_cls.get("mistake_label"):
                    mistake_counter[err_cls["mistake_label"]] += 1
                elif st.get("verdict") == "UNPARSEABLE":
                    mistake_counter["Syntax / Parse Error"] += 1
            elif st.get("law_mismatch"):
                mistake_counter["Cited Law Mismatch"] += 1

    per_question_avg = []
    for qid, info in per_q.items():
        cnt = info["scripts_count"]
        avg_score = round(info["total_awarded_sum"] / cnt, 2) if cnt else 0.0
        avg_max = round(info["total_max_sum"] / cnt, 2) if cnt else 0.0
        avg_pct = round((info["total_awarded_sum"] / info["total_max_sum"]) * 100.0, 1) if info["total_max_sum"] else 0.0
        per_question_avg.append({
            "question_id": qid,
            "title": info["title"],
            "type": info["type"],
            "scripts_count": cnt,
            "avg_score": avg_score,
            "avg_max": avg_max,
            "avg_pct": avg_pct,
        })

    total_scripts = len(scripts)
    manual_minutes = round(total_scripts * minutes_per_script, 1)
    # Assume flagged review scripts take ~1 min each and auto-verified take ~0.2 min
    assisted_minutes = round(needs_review_count * 1.0 + max(0, total_scripts - needs_review_count) * 0.2, 1)
    time_saved_minutes = round(max(0.0, manual_minutes - assisted_minutes), 1)

    most_common_failing = (
        {"step": failing_steps_counter.most_common(1)[0][0], "count": failing_steps_counter.most_common(1)[0][1]}
        if failing_steps_counter
        else None
    )
    most_common_mistake = (
        {"mistake": mistake_counter.most_common(1)[0][0], "count": mistake_counter.most_common(1)[0][1]}
        if mistake_counter
        else None
    )

    return {
        "total_scripts": total_scripts,
        "confirmed_count": confirmed_count,
        "needs_human_review_count": needs_review_count,
        "ecf_applied_count": ecf_count,
        "score_distribution": [{"range": k, "count": v} for k, v in buckets.items()],
        "per_question_average": per_question_avg,
        "most_common_failing_step": most_common_failing,
        "most_common_mistake_type": most_common_mistake,
        "mistake_breakdown": [{"mistake": k, "count": v} for k, v in mistake_counter.most_common()],
        "time_saved": {
            "minutes_per_script_manual": minutes_per_script,
            "manual_total_minutes": manual_minutes,
            "stepcheck_assisted_minutes": assisted_minutes,
            "estimated_saved_minutes": time_saved_minutes,
        },
    }


@app.get("/api/export/csv")
def api_export_csv(db: Session = Depends(get_db)) -> Response:
    seed_samples_if_missing()
    scripts = [s.to_dict() for s in db.query(ScriptModel).order_by(ScriptModel.student_id.asc()).all()]

    buf = io.StringIO()
    fields = [
        "script_id",
        "student_id",
        "student_name",
        "question_id",
        "step_marks",
        "method_marks",
        "final_answer_marks",
        "presentation_marks",
        "total_awarded",
        "total_max",
        "ecf_used",
        "needs_human_review",
        "evaluator_confirmed",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for sc in scripts:
        g = sc["grading"]
        bd = g.get("breakdown", {})
        writer.writerow({
            "script_id": sc["id"],
            "student_id": sc["student_id"],
            "student_name": sc["student_name"],
            "question_id": sc["question_id"],
            "step_marks": bd.get("step_marks", 0.0),
            "method_marks": bd.get("method_marks", 0.0),
            "final_answer_marks": bd.get("final_answer_marks", 0.0),
            "presentation_marks": bd.get("presentation_marks", 0.0),
            "total_awarded": g.get("total_awarded", 0.0),
            "total_max": g.get("total_max", 0.0),
            "ecf_used": g.get("ecf_used", False),
            "needs_human_review": g.get("needs_human_review", False),
            "evaluator_confirmed": sc.get("evaluator_confirmed", False),
        })

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="StepCheck_Marks_Sheet.csv"'},
    )


@app.get("/api/scripts/{script_id}/pdf")
def api_export_student_pdf(script_id: str, db: Session = Depends(get_db)) -> Response:
    seed_samples_if_missing()
    sc = db.query(ScriptModel).filter(ScriptModel.id == script_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail=f"Script '{script_id}' not found.")
    q = db.query(QuestionModel).filter(QuestionModel.id == sc.question_id).first()
    pdf_bytes = generate_student_feedback_pdf(sc.to_dict(), q.to_dict() if q else {})
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="StepCheck_Feedback_{script_id}.pdf"'},
    )


# Serve built Vite frontend (used in production / Vercel deployment)
_FRONTEND_DIST = os.path.join(PROJECT_ROOT, "frontend", "dist")
_FRONTEND_ASSETS = os.path.join(_FRONTEND_DIST, "assets")
if os.path.isdir(_FRONTEND_ASSETS):
    app.mount("/assets", StaticFiles(directory=_FRONTEND_ASSETS), name="frontend_assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str) -> Response:
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="Not Found")
    index_file = os.path.join(_FRONTEND_DIST, "index.html")
    if os.path.isfile(index_file):
        return FileResponse(index_file)
    return Response(content="StepCheck API running. Start frontend dev server on port 5173.", media_type="text/plain")

