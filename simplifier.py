"""
simplifier.py - Propositional Logic Simplification using Logical Equivalences.

Provides:
- eliminate_implications(expr): p -> q  =>  ~p | q
- eliminate_iff(expr): p <-> q  =>  (p -> q) & (q -> p)
- apply_demorgan(expr): ~(p & q) => ~p | ~q,  ~(p | q) => ~p & ~q
- remove_double_negation(expr): ~~p => p
- simplify(expr): repeatedly applies equivalence rules and returns a list of
  (rule_name, resulting_expression) steps.
"""

from typing import List, Tuple

from expr_parser import And, Const, Iff, Implies, Node, Not, Or, Var


def eliminate_iff(expr: Node) -> Node:
    """
    Replace biconditionals: p <-> q  =>  (p -> q) & (q -> p).
    Recursively applied to all sub-expressions.
    """
    if isinstance(expr, Iff):
        left_sub = eliminate_iff(expr.left)
        right_sub = eliminate_iff(expr.right)
        return And(Implies(left_sub, right_sub), Implies(right_sub, left_sub))

    if isinstance(expr, Implies):
        return Implies(eliminate_iff(expr.left), eliminate_iff(expr.right))

    if isinstance(expr, And):
        return And(eliminate_iff(expr.left), eliminate_iff(expr.right))

    if isinstance(expr, Or):
        return Or(eliminate_iff(expr.left), eliminate_iff(expr.right))

    if isinstance(expr, Not):
        return Not(eliminate_iff(expr.operand))

    return expr


def eliminate_implications(expr: Node) -> Node:
    """
    Replace implications: p -> q  =>  ~p | q.
    Recursively applied to all sub-expressions.
    """
    if isinstance(expr, Implies):
        left_sub = eliminate_implications(expr.left)
        right_sub = eliminate_implications(expr.right)
        return Or(Not(left_sub), right_sub)

    if isinstance(expr, Iff):
        return Iff(eliminate_implications(expr.left), eliminate_implications(expr.right))

    if isinstance(expr, And):
        return And(eliminate_implications(expr.left), eliminate_implications(expr.right))

    if isinstance(expr, Or):
        return Or(eliminate_implications(expr.left), eliminate_implications(expr.right))

    if isinstance(expr, Not):
        return Not(eliminate_implications(expr.operand))

    return expr


def apply_demorgan(expr: Node) -> Node:
    """
    Push negations inward using De Morgan's laws:
      ~(A & B) => ~A | ~B
      ~(A | B) => ~A & ~B
    Recursively applied to all sub-expressions.
    """
    if isinstance(expr, Not):
        inner = expr.operand
        if isinstance(inner, And):
            # ~(A & B) => ~A | ~B
            return Or(apply_demorgan(Not(inner.left)), apply_demorgan(Not(inner.right)))
        if isinstance(inner, Or):
            # ~(A | B) => ~A & ~B
            return And(apply_demorgan(Not(inner.left)), apply_demorgan(Not(inner.right)))
        return Not(apply_demorgan(inner))

    if isinstance(expr, And):
        return And(apply_demorgan(expr.left), apply_demorgan(expr.right))

    if isinstance(expr, Or):
        return Or(apply_demorgan(expr.left), apply_demorgan(expr.right))

    if isinstance(expr, Implies):
        return Implies(apply_demorgan(expr.left), apply_demorgan(expr.right))

    if isinstance(expr, Iff):
        return Iff(apply_demorgan(expr.left), apply_demorgan(expr.right))

    return expr


def remove_double_negation(expr: Node) -> Node:
    """
    Remove double negations: ~~A => A.
    Recursively applied throughout the AST.
    """
    if isinstance(expr, Not):
        if isinstance(expr.operand, Not):
            return remove_double_negation(expr.operand.operand)
        return Not(remove_double_negation(expr.operand))

    if isinstance(expr, And):
        return And(remove_double_negation(expr.left), remove_double_negation(expr.right))

    if isinstance(expr, Or):
        return Or(remove_double_negation(expr.left), remove_double_negation(expr.right))

    if isinstance(expr, Implies):
        return Implies(remove_double_negation(expr.left), remove_double_negation(expr.right))

    if isinstance(expr, Iff):
        return Iff(remove_double_negation(expr.left), remove_double_negation(expr.right))

    return expr


def apply_constant_and_idempotence(expr: Node) -> Node:
    """
    Apply algebraic reductions:
      - Constants: ~T => F, ~F => T
      - Identity: A & T => A, A & F => F, A | T => T, A | F => A
      - Idempotence: A & A => A, A | A => A
      - Complement: A & ~A => F, A | ~A => T
    """
    if isinstance(expr, Not):
        sub = apply_constant_and_idempotence(expr.operand)
        if isinstance(sub, Const):
            return Const(not sub.value)
        return Not(sub)

    if isinstance(expr, And):
        left = apply_constant_and_idempotence(expr.left)
        right = apply_constant_and_idempotence(expr.right)

        # Constant rules for AND
        if isinstance(left, Const):
            return right if left.value else Const(False)
        if isinstance(right, Const):
            return left if right.value else Const(False)

        # Idempotence: A & A => A
        if left == right:
            return left

        # Complement: A & ~A => F, ~A & A => F
        if (isinstance(right, Not) and right.operand == left) or \
           (isinstance(left, Not) and left.operand == right):
            return Const(False)

        return And(left, right)

    if isinstance(expr, Or):
        left = apply_constant_and_idempotence(expr.left)
        right = apply_constant_and_idempotence(expr.right)

        # Constant rules for OR
        if isinstance(left, Const):
            return Const(True) if left.value else right
        if isinstance(right, Const):
            return Const(True) if right.value else left

        # Idempotence: A | A => A
        if left == right:
            return left

        # Complement: A | ~A => T, ~A | A => T
        if (isinstance(right, Not) and right.operand == left) or \
           (isinstance(left, Not) and left.operand == right):
            return Const(True)

        return Or(left, right)

    if isinstance(expr, Implies):
        return Implies(
            apply_constant_and_idempotence(expr.left),
            apply_constant_and_idempotence(expr.right)
        )

    if isinstance(expr, Iff):
        return Iff(
            apply_constant_and_idempotence(expr.left),
            apply_constant_and_idempotence(expr.right)
        )

    return expr


def simplify(expr: Node) -> List[Tuple[str, Node]]:
    """
    Simplify an expression step-by-step applying standard logical equivalences:
      1. Eliminate biconditionals (Iff)
      2. Eliminate implications (Implies)
      3. Push negations inward (De Morgan's Laws)
      4. Remove double negations
      5. Apply Idempotence, Identity, and Complement laws

    Repeats until no further changes occur.
    Returns:
        List of tuples: [(rule_name, resulting_expression), ...]
    """
    steps: List[Tuple[str, Node]] = []
    current = expr

    # List of transformation passes
    passes = [
        ("Eliminate biconditionals (<->)", eliminate_iff),
        ("Eliminate implications (->)", eliminate_implications),
        ("Apply De Morgan's laws", apply_demorgan),
        ("Remove double negations (~~)", remove_double_negation),
        ("Apply identity, complement, and idempotence laws", apply_constant_and_idempotence),
    ]

    max_iterations = 20
    iteration = 0

    while iteration < max_iterations:
        changed_in_loop = False
        iteration += 1

        for rule_name, rule_func in passes:
            new_expr = rule_func(current)
            if new_expr != current:
                steps.append((rule_name, new_expr))
                current = new_expr
                changed_in_loop = True

        if not changed_in_loop:
            break

    if not steps:
        steps.append(("Expression is already in simplified form", current))

    return steps
