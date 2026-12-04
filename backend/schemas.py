"""
backend/schemas.py - Pydantic request schemas for StepCheck API.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RubricPayload(BaseModel):
    step_marks: float = 4.0
    method_marks: float = 2.0
    final_answer_marks: float = 2.0
    presentation_marks: float = 1.0
    unjustified_partial_ratio: float = Field(default=0.5, ge=0.0, le=1.0)


class QuestionCreateRequest(BaseModel):
    id: Optional[str] = None
    title: str = Field(..., min_length=1, max_length=200)
    type: str = "equivalence_proof"
    prompt: str = Field(..., min_length=1)
    start_expr: Optional[str] = None
    answer_key: Optional[str] = None
    target_form: Optional[str] = None
    premises: Optional[List[str]] = None
    conclusion: Optional[str] = None
    auto_compute_key: bool = True
    rubric: RubricPayload = Field(default_factory=RubricPayload)


class AutoKeyRequest(BaseModel):
    type: str = "simplification"
    start_expr: Optional[str] = None
    target_form: Optional[str] = "CNF"
    premises: Optional[List[str]] = None
    conclusion: Optional[str] = None


class StepLineInput(BaseModel):
    line_num: Optional[int] = None
    formula: str
    cited_law: Optional[str] = ""
    cited_lines: Optional[List[int]] = None


class ScriptGradeRequest(BaseModel):
    id: Optional[str] = None
    student_id: str = "STU-001"
    student_name: str = "Student"
    question_id: str
    lines: List[StepLineInput] = Field(default_factory=list)
    raw_text: Optional[str] = None
    truth_table_grid: Optional[List[List[str]]] = None


class BatchScriptsRequest(BaseModel):
    question_id: Optional[str] = None
    scripts: Optional[List[ScriptGradeRequest]] = None
    csv_text: Optional[str] = None


class StepOverrideItem(BaseModel):
    line_num: int
    marks_awarded: float
    comment: str = ""


class OverrideMarksRequest(BaseModel):
    step_overrides: List[StepOverrideItem] = Field(default_factory=list)
    method_override: Optional[float] = None
    final_override: Optional[float] = None
    presentation_override: Optional[float] = None
    evaluator_note: Optional[str] = None
