"""
backend/database.py - SQLite persistence via SQLAlchemy for StepCheck questions & graded scripts.
"""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict

from sqlalchemy import Boolean, Column, DateTime, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BACKEND_DIR, "stepcheck.db")
if os.environ.get("STEPCHECK_DB_URL"):
    DATABASE_URL = os.environ["STEPCHECK_DB_URL"]
elif os.environ.get("VERCEL"):
    DATABASE_URL = "sqlite:////tmp/stepcheck.db"
else:
    DATABASE_URL = f"sqlite:///{DEFAULT_DB_PATH}"

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class QuestionModel(Base):
    __tablename__ = "stepcheck_questions"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    type = Column(String, nullable=False)
    prompt = Column(Text, nullable=False)
    start_expr = Column(Text, nullable=True)
    answer_key = Column(Text, nullable=True)
    target_form = Column(String, nullable=True)
    premises_json = Column(Text, nullable=True)
    conclusion = Column(Text, nullable=True)
    rubric_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "type": self.type,
            "prompt": self.prompt,
            "start_expr": self.start_expr,
            "answer_key": self.answer_key,
            "target_form": self.target_form,
            "premises": json.loads(self.premises_json) if self.premises_json else None,
            "conclusion": self.conclusion,
            "rubric": json.loads(self.rubric_json),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ScriptModel(Base):
    __tablename__ = "stepcheck_scripts"

    id = Column(String, primary_key=True, index=True)
    student_id = Column(String, nullable=False, index=True)
    student_name = Column(String, nullable=False, default="Student")
    question_id = Column(String, nullable=False, index=True)
    lines_json = Column(Text, nullable=False)
    truth_table_json = Column(Text, nullable=True)
    grading_json = Column(Text, nullable=False)
    evaluator_confirmed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "student_id": self.student_id,
            "student_name": self.student_name,
            "question_id": self.question_id,
            "lines": json.loads(self.lines_json),
            "truth_table_grid": json.loads(self.truth_table_json) if self.truth_table_json else None,
            "grading": json.loads(self.grading_json),
            "evaluator_confirmed": bool(self.evaluator_confirmed),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
