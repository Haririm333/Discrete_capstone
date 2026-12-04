"""
utils.py - Terminal Formatting, UI Presentation, and Display Helpers.

Provides:
- print_banner(title, subtitle): Formatted project banners
- print_header(title): Section divider headers
- print_success(msg), print_error(msg), print_warning(msg), print_info(msg)
- format_table(headers, rows): Generic aligned ASCII table builder
- print_argument_table(premises, conclusion, validity_data): Dedicated argument analysis table
"""

import os
import sys
from typing import Any, Dict, List, Optional

from expr_parser import Node
from truth_table import format_bool


# Check whether terminal supports ANSI colors
def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if not sys.stdout.isatty():
        return False
    if sys.platform == "win32":
        return os.environ.get("ANSICON") is not None or "WT_SESSION" in os.environ or os.environ.get("TERM_PROGRAM") is not None or True
    return True

USE_COLOR = _supports_color()

# ANSI Color codes
BOLD = "\033[1m" if USE_COLOR else ""
GREEN = "\033[92m" if USE_COLOR else ""
CYAN = "\033[96m" if USE_COLOR else ""
YELLOW = "\033[93m" if USE_COLOR else ""
RED = "\033[91m" if USE_COLOR else ""
MAGENTA = "\033[95m" if USE_COLOR else ""
RESET = "\033[0m" if USE_COLOR else ""


def print_banner(title: str, subtitle: Optional[str] = None) -> None:
    """Print an attractive bordered banner."""
    width = 75
    border = "=" * width
    print(f"\n{CYAN}{border}")
    print(f"{BOLD}{title.center(width)}{RESET}")
    if subtitle:
        print(f"{subtitle.center(width)}")
    print(f"{CYAN}{border}{RESET}\n")


def print_header(title: str) -> None:
    """Print a section header with decorative styling."""
    width = 75
    print(f"\n{BOLD}{MAGENTA}[ {title.upper()} ]{RESET}")
    print(f"{MAGENTA}{'-' * width}{RESET}")


def print_success(msg: str) -> None:
    """Print a success message in green."""
    print(f"{GREEN}[OK]{RESET} {msg}")


def print_error(msg: str) -> None:
    """Print an error message in red."""
    print(f"{RED}[ERROR]{RESET} {msg}")


def print_warning(msg: str) -> None:
    """Print a warning message in yellow."""
    print(f"{YELLOW}[WARNING]{RESET} {msg}")


def print_info(msg: str) -> None:
    """Print an informational message in cyan."""
    print(f"{CYAN}[INFO]{RESET} {msg}")


def format_table(headers: List[str], rows: List[List[str]]) -> str:
    """Build an aligned ASCII grid table from headers and row cells."""
    if not headers:
        return ""

    num_cols = len(headers)
    col_widths = [len(h) for h in headers]

    for row in rows:
        for i in range(num_cols):
            cell_len = len(row[i]) if i < len(row) else 0
            if cell_len > col_widths[i]:
                col_widths[i] = cell_len

    # Add padding
    col_widths = [w + 2 for w in col_widths]

    # Header line
    header_str = " | ".join(h.center(col_widths[i]) for i, h in enumerate(headers))
    divider_str = "-+-".join("-" * w for w in col_widths)

    lines = [header_str, divider_str]
    for row in rows:
        row_cells = []
        for i in range(num_cols):
            val = row[i] if i < len(row) else ""
            row_cells.append(val.center(col_widths[i]))
        lines.append(" | ".join(row_cells))

    return "\n".join(lines)


def print_argument_table(premises: List[Node], conclusion: Node, val_data: Dict[str, Any]) -> None:
    """
    Print an argument analysis truth table highlighting premise columns,
    conclusion column, critical rows (where all premises are True), and
    flagging any counterexample rows.
    """
    all_vars = val_data["all_variables"]
    rows = val_data["rows_data"]

    headers = list(all_vars)
    for i, p in enumerate(premises, 1):
        headers.append(f"P{i}: {p}")
    headers.append(f"C: {conclusion}")
    headers.append("Row Status")

    formatted_rows = []
    for row in rows:
        cells = []
        # Variables
        for v in all_vars:
            cells.append(format_bool(row["assignment"][v]))
        # Premises
        for p_val in row["premise_vals"]:
            cells.append(format_bool(p_val))
        # Conclusion
        cells.append(format_bool(row["conclusion_val"]))

        # Status
        if row["all_premises_true"]:
            if row["conclusion_val"]:
                cells.append(f"{GREEN}CRITICAL (Valid){RESET}")
            else:
                cells.append(f"{RED}COUNTEREXAMPLE{RESET}")
        else:
            cells.append("Non-critical")

        formatted_rows.append(cells)

    print(format_table(headers, formatted_rows))
