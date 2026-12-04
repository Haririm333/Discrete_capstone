"""
grading/models.py - Shared data models, safe parser wrapper, and 10-variable cap guard.
"""

import os
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# Ensure project root is importable
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import Node, ParseError, parse
from truth_table import get_variables

MAX_VARIABLES = 10


@dataclass
class GradeResult:
    """Standardized return object for every question grader."""
    marks_awarded: float
    marks_max: float
    verdict: str  # "correct" | "partial" | "incorrect" | "unattempted" | "syntax_error" | "limit_exceeded"
    explanation: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "marks_awarded": round(self.marks_awarded, 4),
            "marks_max": round(self.marks_max, 4),
            "verdict": self.verdict,
            "explanation": self.explanation,
            "details": self.details,
        }


def safe_parse(text: Optional[str]) -> Tuple[Optional[Node], Optional[str], Optional[int]]:
    """
    Parse an expression string using expr_parser.parse without raising.

    Returns:
        (ast_node, error_message, column_1_based)
    """
    if text is None or not str(text).strip():
        return None, "Empty expression provided.", None

    try:
        node = parse(str(text).strip())
        return node, None, None
    except ParseError as exc:
        col = (exc.position + 1) if exc.position is not None else None
        if col is not None:
            msg = f"Syntax error at column {col}: {exc.message}"
        else:
            msg = f"Syntax error: {exc.message}"
        return None, msg, col


def check_variable_cap(nodes: List[Node]) -> Tuple[bool, List[str], Optional[str]]:
    """
    Enforce the 10-variable safety cap across one or more AST nodes.

    Returns:
        (ok, sorted_variables, error_message_if_exceeded)
    """
    all_vars = set()
    for node in nodes:
        if node is not None:
            all_vars |= set(get_variables(node))
    sorted_vars = sorted(all_vars)
    if len(sorted_vars) > MAX_VARIABLES:
        return (
            False,
            sorted_vars,
            (
                f"Expression(s) involve {len(sorted_vars)} distinct variables, "
                f"exceeding the {MAX_VARIABLES}-variable safety cap (max 1024 truth-table rows)."
            ),
        )
    return True, sorted_vars, None
