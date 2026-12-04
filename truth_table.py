"""
truth_table.py - Truth Table Generation and Expression Evaluation.

Provides:
- get_variables(expr): extracts sorted list of unique propositional variables
- evaluate(expr, assignment): computes boolean truth value recursively
- generate_table(expr): builds full truth table with sub-expressions (<= 4 variables)
- print_table(expr): pretty prints the table with aligned T/F columns
- Safety limit of 10 variables to prevent exponential blow-up
"""

import itertools
from typing import Any, Dict, List, Set, Tuple

from expr_parser import And, Const, Iff, Implies, Node, Not, Or, Var


def get_variables(expr: Node) -> List[str]:
    """Return a sorted list of unique variable names appearing in the expression."""
    return sorted(list(expr.get_variables()))


def evaluate(expr: Node, assignment: Dict[str, bool]) -> bool:
    """
    Recursively evaluate an AST expression given a variable truth assignment.

    Parameters:
        expr: Node - Root of the expression tree
        assignment: Dict[str, bool] - Map of variable names to True/False

    Returns:
        bool - Resulting truth value
    """
    if isinstance(expr, Const):
        return expr.value

    if isinstance(expr, Var):
        if expr.name not in assignment:
            raise KeyError(f"Variable '{expr.name}' missing from assignment.")
        return bool(assignment[expr.name])

    if isinstance(expr, Not):
        return not evaluate(expr.operand, assignment)

    if isinstance(expr, And):
        return evaluate(expr.left, assignment) and evaluate(expr.right, assignment)

    if isinstance(expr, Or):
        return evaluate(expr.left, assignment) or evaluate(expr.right, assignment)

    if isinstance(expr, Implies):
        # p -> q is equivalent to (~p) or q
        val_left = evaluate(expr.left, assignment)
        val_right = evaluate(expr.right, assignment)
        return (not val_left) or val_right

    if isinstance(expr, Iff):
        val_left = evaluate(expr.left, assignment)
        val_right = evaluate(expr.right, assignment)
        return val_left == val_right

    raise TypeError(f"Unknown node type: {type(expr).__name__}")


def get_subexpressions(expr: Node) -> List[Node]:
    """
    Extract intermediate non-trivial sub-expressions in post-order (bottom-up),
    excluding bare variables and the root expression itself.
    Ensures sub-expressions are ordered from simpler components to larger ones.
    """
    visited: Set[Node] = set()
    ordered_subs: List[Node] = []

    def traverse(node: Node):
        if isinstance(node, Var):
            return
        if isinstance(node, Not):
            traverse(node.operand)
        elif isinstance(node, (And, Or, Implies, Iff)):
            traverse(node.left)
            traverse(node.right)

        if node != expr and node not in visited:
            visited.add(node)
            ordered_subs.append(node)

    traverse(expr)
    return ordered_subs


def generate_table(expr: Node) -> Dict[str, Any]:
    """
    Generate truth table data for the given expression.

    Returns:
        dict with keys:
          - 'variables': list of var names
          - 'subexpressions': list of sub-expression nodes (only if len(variables) <= 4)
          - 'expression': expr
          - 'rows': list of dicts: {'assignment': {...}, 'subs': [...], 'result': bool}
          - 'error': error message if variable limit exceeded, else None
    """
    variables = get_variables(expr)
    if len(variables) > 10:
        return {
            "error": f"Expression contains {len(variables)} variables. Truth table generation is limited to 10 variables (max 1024 rows) to prevent resource exhaustion."
        }

    # Include intermediate sub-expressions if 4 or fewer variables
    subs: List[Node] = get_subexpressions(expr) if len(variables) <= 4 else []

    rows = []
    # Standard truth table order: True first, False second
    for truth_values in itertools.product([True, False], repeat=len(variables)):
        assignment = dict(zip(variables, truth_values))
        sub_results = [evaluate(sub, assignment) for sub in subs]
        main_result = evaluate(expr, assignment)
        rows.append({
            "assignment": assignment,
            "subs": sub_results,
            "result": main_result
        })

    return {
        "variables": variables,
        "subexpressions": subs,
        "expression": expr,
        "rows": rows,
        "error": None
    }


def format_bool(val: bool) -> str:
    """Format boolean as 'T' or 'F'."""
    return "T" if val else "F"


def print_table(expr: Node) -> str:
    """
    Generate and print a neatly formatted truth table with aligned T/F columns.
    Returns the string representation of the table.
    """
    data = generate_table(expr)
    if data.get("error"):
        output = f"[WARNING] {data['error']}"
        print(output)
        return output

    variables: List[str] = data["variables"]
    subs: List[Node] = data["subexpressions"]
    main_expr_str = str(expr)
    rows = data["rows"]

    # If no variables (e.g. constant expression, though rare in purely variable AST)
    if not variables:
        res_str = format_bool(evaluate(expr, {}))
        output = f"Expression: {main_expr_str}\nValue: {res_str}"
        print(output)
        return output

    # Build column headers
    # Variable headers, Sub-expression headers, Final Expression header
    col_headers: List[str] = []
    for v in variables:
        col_headers.append(v)
    for sub in subs:
        col_headers.append(str(sub))
    col_headers.append(main_expr_str)

    # Determine column widths
    col_widths = [max(len(h), 3) for h in col_headers]

    # Build header line
    header_cells = [h.center(w) for h, w in zip(col_headers, col_widths)]
    header_line = " | ".join(header_cells)
    divider_line = "-+-".join(["-" * w for w in col_widths])

    lines = [
        f"Truth Table for: {main_expr_str}",
        f"Variables: {len(variables)} | Rows: {len(rows)}",
        "",
        header_line,
        divider_line
    ]

    for row in rows:
        cells: List[str] = []
        for v in variables:
            cells.append(format_bool(row["assignment"][v]))
        for sub_val in row["subs"]:
            cells.append(format_bool(sub_val))
        cells.append(format_bool(row["result"]))

        row_str = " | ".join(val.center(w) for val, w in zip(cells, col_widths))
        lines.append(row_str)

    full_output = "\n".join(lines)
    print(full_output)
    return full_output
