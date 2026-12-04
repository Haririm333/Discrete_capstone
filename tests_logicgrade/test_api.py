"""
tests_logicgrade/test_api.py - FastAPI endpoint integration tests using an isolated SQLite DB.
"""

import os
import sys
import tempfile

# Point SQLAlchemy to an isolated temporary DB before importing backend.main
_TEMP_DB = os.path.join(tempfile.gettempdir(), "logicgrade_api_test.db")
if os.path.exists(_TEMP_DB):
    os.remove(_TEMP_DB)
os.environ["LOGICGRADE_DB_URL"] = f"sqlite:///{_TEMP_DB}"

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi.testclient import TestClient
from backend.main import app


def test_health_schemes_and_question_bank():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["max_variables"] == 10

        rs = client.get("/api/schemes")
        assert rs.status_code == 200
        names = [s["name"] for s in rs.json()["schemes"]]
        assert set(["NEET", "JEE", "SAT", "BOARD", "CUSTOM"]).issubset(set(names))

        rq = client.get("/api/questions")
        assert rq.status_code == 200
        assert rq.json()["count"] >= 60

        rg = client.post("/api/questions/generate", json={"q_type": "normal_form", "difficulty": "medium", "count": 2, "seed": 7})
        assert rg.status_code == 200
        assert rg.json()["count"] == 2
        assert "computed_key" in rg.json()["questions"][0]


def test_demo_paper_start_submit_review_and_pdf():
    with TestClient(app) as client:
        rp = client.get("/api/papers")
        assert rp.status_code == 200
        paper_ids = [p["id"] for p in rp.json()["papers"]]
        assert "demo-seed-paper" in paper_ids

        # Start demo paper in SAT mode
        start_res = client.post(
            "/api/exams/start",
            json={"student_name": "TestStudent", "paper_id": "demo-seed-paper", "scheme": "SAT", "duration_minutes": 15},
        )
        assert start_res.status_code == 200
        session = start_res.json()
        assert len(session["questions"]) == 8
        # Ensure keys are NOT leaked to exam screen
        for q in session["questions"]:
            assert "computed_key" not in q

        answers = {
            "Q01": "Tautology",
            "Q09": [["T", "T"], ["F", "F"], ["T", "F"], ["T", "F"]],
            "Q17": "Yes",
            "Q33": {"p": True, "q": True},
            "Q25": {"verdict": "Valid"},
            "Q41": "(~p | q) & p",
            "Q49": "p & q",
            "Q57": "1. p -> q | Premise | -\n2. p | Premise | -\n3. q | Modus Ponens | 1, 2",
        }
        timings = {q["id"]: 12 for q in session["questions"]}

        sub_res = client.post(
            "/api/exams/submit",
            json={
                "student_name": "TestStudent",
                "paper_id": session["paper_id"],
                "paper_title": session["paper_title"],
                "scheme": "SAT",
                "questions": session["questions"],
                "answers": answers,
                "timings": timings,
            },
        )
        assert sub_res.status_code == 200
        attempt = sub_res.json()
        assert attempt["summary"]["correct"] == 8
        assert attempt["summary"]["sat_scaled"]["total_scaled"] == 1600

        # Retrieve saved attempt
        att_res = client.get(f"/api/attempts/{attempt['id']}")
        assert att_res.status_code == 200
        assert att_res.json()["id"] == attempt["id"]

        # Download PDF scorecard
        pdf_res = client.get(f"/api/attempts/{attempt['id']}/pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-1.4")


def test_teacher_create_paper_and_batch_csv_grading():
    with TestClient(app) as client:
        create_res = client.post(
            "/api/papers",
            json={
                "title": "Midterm Quiz",
                "scheme": "NEET",
                "difficulty": "easy",
                "duration_minutes": 10,
                "question_ids": ["Q01", "Q17", "Q26"],
            },
        )
        assert create_res.status_code == 200
        paper_id = create_res.json()["id"]

        csv_payload = (
            "student_name,Q01,Q17,Q26\n"
            'Alice,Tautology,Yes,"Invalid: p=F, q=T"\n'
            "Bob,Contradiction,Yes,Valid\n"
        )
        batch_res = client.post(
            "/api/teacher/batch-grade",
            json={"paper_id": paper_id, "scheme": "NEET", "csv_text": csv_payload},
        )
        assert batch_res.status_code == 200
        data = batch_res.json()
        assert data["student_count"] == 2
        # Alice: 3 correct * 4 = 12
        assert data["students"][0]["summary"]["total_score"] == 12.0
        # Bob: 1 correct (+4) + 2 wrong (-2) = 2.0
        assert data["students"][1]["summary"]["total_score"] == 2.0
        assert "Alice,NEET,12.0" in data["export_csv"]
