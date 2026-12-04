"""
tests_stepcheck/test_samples.py - Verifies all seeded scripts in samples/stepcheck_samples.json
against samples/EXPECTED.md, tests FastAPI endpoints, and benchmarks 100 scripts.
"""

import json
import os
import sys
import tempfile
import time

_TEMP_DB = os.path.join(tempfile.gettempdir(), "stepcheck_pytest.db")
if os.path.exists(_TEMP_DB):
    os.remove(_TEMP_DB)
os.environ["STEPCHECK_DB_URL"] = f"sqlite:///{_TEMP_DB}"

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi.testclient import TestClient
from backend.main import app
from stepcheck.marking import grade_script


def test_expected_verdicts_on_all_sample_scripts():
    """Assert exact verdicts listed in samples/EXPECTED.md."""
    with open(os.path.join(PROJECT_ROOT, "samples", "stepcheck_samples.json"), "r", encoding="utf-8") as f:
        data = json.load(f)

    q_map = {q["id"]: q for q in data["questions"]}
    s_map = {s["id"]: s for s in data["scripts"]}

    # S01_Correct
    r1 = grade_script(q_map["Q_EQ_DEMORGAN"], s_map["S01_Correct"]["lines"])
    assert [s["verdict"] for s in r1["steps"]] == ["VALID_JUSTIFIED", "VALID_JUSTIFIED", "VALID_JUSTIFIED"]
    assert r1["final_matches_key"] is True
    assert r1["ecf_used"] is False
    assert r1["needs_human_review"] is False
    assert r1["total_awarded"] == 9.0

    # S02_Wrong_DeMorgan
    r2 = grade_script(q_map["Q_EQ_DEMORGAN"], s_map["S02_Wrong_DeMorgan"]["lines"])
    assert [s["verdict"] for s in r2["steps"]] == ["VALID_JUSTIFIED", "INVALID", "VALID_JUSTIFIED"]
    assert r2["first_error_line"] == 2
    assert r2["steps"][1]["error_classification"]["mistake_code"] == "demorgan_op_not_swapped"
    assert r2["steps"][1]["counterexample"] is not None
    assert r2["ecf_used"] is True
    assert r2["steps"][2]["ecf_applied"] is True
    assert r2["final_matches_key"] is False

    # S03_Skipped_Step
    r3 = grade_script(q_map["Q_EQ_DEMORGAN"], s_map["S03_Skipped_Step"]["lines"])
    assert [s["verdict"] for s in r3["steps"]] == ["VALID_UNJUSTIFIED"]
    assert r3["final_matches_key"] is True
    assert r3["needs_human_review"] is True
    assert r3["breakdown"]["step_marks"] == 2.0  # 50% of 4.0

    # S04_Wrong_Law_Cited
    r4 = grade_script(q_map["Q_EQ_DEMORGAN"], s_map["S04_Wrong_Law_Cited"]["lines"])
    assert [s["verdict"] for s in r4["steps"]] == ["VALID_JUSTIFIED", "VALID_JUSTIFIED", "VALID_JUSTIFIED"]
    assert r4["steps"][1]["law_mismatch"] is True
    assert "De Morgan" in r4["steps"][1]["detected_laws"]
    assert r4["needs_human_review"] is True

    # S05_Syntax_Error
    r5 = grade_script(q_map["Q_EQ_DEMORGAN"], s_map["S05_Syntax_Error"]["lines"])
    assert r5["steps"][0]["verdict"] == "UNPARSEABLE"
    assert r5["steps"][0]["parse_error_col"] == 2
    assert r5["needs_human_review"] is True

    # S06_Set_DeMorgan_Correct
    r6 = grade_script(q_map["Q_SET_DEMORGAN"], s_map["S06_Set_DeMorgan_Correct"]["lines"])
    assert [s["verdict"] for s in r6["steps"]] == ["VALID_JUSTIFIED", "VALID_JUSTIFIED"]
    assert r6["final_matches_key"] is True
    assert r6["total_awarded"] == 9.0

    # S07_Deduction_Correct
    r7 = grade_script(q_map["Q_DED_SYLLOGISM"], s_map["S07_Deduction_Correct"]["lines"])
    assert all(s["verdict"] == "VALID_JUSTIFIED" for s in r7["steps"])
    assert r7["final_matches_key"] is True
    assert r7["total_awarded"] == 9.0

    # S08_CNF_Steps_Correct
    r8 = grade_script(q_map["Q_CNF_CONV"], s_map["S08_CNF_Steps_Correct"]["lines"])
    assert [s["verdict"] for s in r8["steps"]] == ["VALID_JUSTIFIED", "VALID_JUSTIFIED"]
    assert r8["final_matches_key"] is True
    assert r8["total_awarded"] == 9.0

    # S09_Bool_Simp_Correct
    r9 = grade_script(q_map["Q_BOOL_SIMP"], s_map["S09_Bool_Simp_Correct"]["lines"])
    assert all(s["verdict"] == "VALID_JUSTIFIED" for s in r9["steps"])
    assert r9["final_matches_key"] is True
    assert r9["total_awarded"] == 9.0


def test_stepcheck_api_endpoints():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/questions").json()["count"] >= 5
        assert client.get("/api/scripts").json()["count"] >= 9

        # Create question with auto-computed key
        cq = client.post(
            "/api/questions",
            json={
                "title": "Double Negation Simplification",
                "type": "simplification",
                "prompt": "Simplify ~~(p & q)",
                "start_expr": "~~(p & q)",
                "auto_compute_key": True,
            },
        )
        assert cq.status_code == 200
        new_qid = cq.json()["id"]
        assert cq.json()["answer_key"] == "p & q"

        # Grade single script via raw_text
        gs = client.post(
            "/api/scripts/grade",
            json={
                "student_id": "STU-900",
                "student_name": "Tester",
                "question_id": new_qid,
                "raw_text": "1. p & q | Double Negation",
            },
        )
        assert gs.status_code == 200
        sid = gs.json()["id"]
        assert gs.json()["grading"]["total_awarded"] == 9.0

        # Evaluator override
        ov = client.post(
            f"/api/scripts/{sid}/override",
            json={"step_overrides": [{"line_num": 1, "marks_awarded": 3.5, "comment": "Checked"}], "evaluator_note": "OK"},
        )
        assert ov.status_code == 200
        assert ov.json()["evaluator_confirmed"] is True

        # Dashboard, CSV export, PDF export
        dash = client.get("/api/dashboard?minutes_per_script=4")
        assert dash.status_code == 200
        assert dash.json()["total_scripts"] >= 10

        csv_res = client.get("/api/export/csv")
        assert csv_res.status_code == 200
        assert "STU-900" in csv_res.text

        pdf_res = client.get(f"/api/scripts/{sid}/pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF-1.4")


def test_benchmark_100_scripts():
    """Benchmark time to grade 100 realistic scripts."""
    with open(os.path.join(PROJECT_ROOT, "samples", "stepcheck_samples.json"), "r", encoding="utf-8") as f:
        data = json.load(f)
    q = data["questions"][0]  # Q_EQ_DEMORGAN
    sample_scripts = [s for s in data["scripts"] if s["question_id"] == "Q_EQ_DEMORGAN"]

    t0 = time.perf_counter()
    for i in range(100):
        sc = sample_scripts[i % len(sample_scripts)]
        res = grade_script(q, sc["lines"])
        assert "total_awarded" in res
    elapsed = time.perf_counter() - t0
    print(f"\n[Benchmark] Graded 100 scripts in {elapsed:.3f}s ({elapsed * 10:.2f} ms/script)")
    assert elapsed < 10.0
