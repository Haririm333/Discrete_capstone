"""
main.py - Interactive CLI for SAT Solver and Logic Validator.
Capstone Project for Discrete Mathematics (Unit I: Propositional Calculus).

Features:
  1. Analyse an expression (Truth Table, Simplification Steps, CNF, DNF, Classification, Models)
  2. Check an argument (Premises + Conclusion, Validity, Truth Table Evidence, Inference Steps)
  3. Compare two expressions for Logical Equivalence
  4. Run built-in Capstone Examples
  5. Exit
"""

import sys
from typing import List, Optional

from argument_checker import apply_rules, is_valid
from expr_parser import ParseError, parse
from normal_forms import print_clause_form, verify_equivalence
from satisfiability import classify, dpll_solve, find_all_assignments, find_assignment
from simplifier import simplify
from truth_table import print_table
from utils import (
    BOLD,
    CYAN,
    GREEN,
    MAGENTA,
    RED,
    RESET,
    YELLOW,
    print_argument_table,
    print_banner,
    print_error,
    print_header,
    print_info,
    print_success,
    print_warning,
)


def prompt_expression(prompt_text: str = "Enter propositional expression: ") -> Optional[str]:
    """Safely prompt the user for an expression string."""
    try:
        user_input = input(f"{BOLD}{prompt_text}{RESET}").strip()
        return user_input
    except (EOFError, KeyboardInterrupt):
        print("\nOperation cancelled.")
        return None


def analyse_expression_interactive(expr_str: Optional[str] = None) -> None:
    """Option 1: Complete analysis of a single propositional expression."""
    print_header("Analyse Propositional Logic Expression")
    print_info("Operators: NOT (~ or !), AND (& or ^), OR (| or v), ->, <->. Variables: p, q, etc.")

    if expr_str is None:
        expr_str = prompt_expression("Expression: ")
        if not expr_str:
            print_error("No expression entered.")
            return

    try:
        expr = parse(expr_str)
    except ParseError as e:
        print_error(str(e))
        return

    print_info(f"Parsed Expression AST: {repr(expr)}")
    print_info(f"Standard Notation    : {expr}")

    # 1. Truth Table
    print_header("1. Truth Table")
    print_table(expr)

    # 2. Step-by-Step Simplification
    print_header("2. Logical Simplification Steps")
    steps = simplify(expr)
    for i, (rule_name, step_expr) in enumerate(steps, 1):
        print(f"  Step {i}: {rule_name.ljust(48)} => {BOLD}{step_expr}{RESET}")

    # 3. Normal Forms (CNF and DNF)
    print_header("3. Conjunctive Normal Form (CNF)")
    print_clause_form(expr, "CNF")

    print_header("4. Disjunctive Normal Form (DNF)")
    print_clause_form(expr, "DNF")

    # 4. Classification & SAT Solving
    print_header("5. Satisfiability & Classification")
    classification = classify(expr)
    if classification == "Tautology":
        print(f"Classification: {GREEN}{BOLD}Tautology{RESET} (True under every possible assignment)")
    elif classification == "Contradiction":
        print(f"Classification: {RED}{BOLD}Contradiction{RESET} (False under every possible assignment)")
    else:
        print(f"Classification: {CYAN}{BOLD}Satisfiable (contingency){RESET} (Depends on variable assignments)")

    # Satisfying Assignment
    model = find_assignment(expr)
    if model is not None:
        model_str = ", ".join(f"{k} = {v}" for k, v in sorted(model.items()))
        print(f"Satisfying Assignment (Sample Model): {GREEN}{{{model_str}}}{RESET}")

        dpll_model = dpll_solve(expr)
        if dpll_model:
            dpll_str = ", ".join(f"{k} = {v}" for k, v in sorted(dpll_model.items()))
            print(f"DPLL Solver Result                  : {{{dpll_str}}}")

        all_models = find_all_assignments(expr)
        print(f"Total Satisfying Models             : {len(all_models)}")
    else:
        print(f"Satisfying Assignment: {RED}None (Expression is Unsatisfiable){RESET}")


def check_argument_interactive() -> None:
    """Option 2: Check validity of an argument (Premises + Conclusion)."""
    print_header("Argument Validity & Proof Checker")
    print_info("Enter premises one per line. Press ENTER on an empty line when finished.")

    premises = []
    idx = 1
    while True:
        line = prompt_expression(f"Premise {idx} (or press Enter to finish): ")
        if line is None:
            return
        if not line:
            if not premises:
                print_warning("No premises entered; checking tautology of conclusion alone.")
            break
        try:
            p_node = parse(line)
            premises.append(p_node)
            idx += 1
        except ParseError as e:
            print_error(f"Invalid premise: {e}. Please re-enter premise {idx}.")

    concl_str = prompt_expression("Conclusion: ")
    if not concl_str:
        print_error("A conclusion must be provided.")
        return
    try:
        conclusion = parse(concl_str)
    except ParseError as e:
        print_error(f"Invalid conclusion: {e}")
        return

    # 1. Truth Table Validity Check
    print_header("Truth Table Evidence")
    val_data = is_valid(premises, conclusion)
    if val_data.get("error"):
        print_error(val_data["error"])
        return

    print_argument_table(premises, conclusion, val_data)

    if val_data["is_valid"]:
        print_success(f"{BOLD}The argument is VALID.{RESET}")
        print_info(f"Verified across {len(val_data['critical_rows'])} critical row(s) where all premises are True.")
    else:
        print_error(f"{BOLD}The argument is INVALID.{RESET}")
        ce = val_data["counterexample"]
        ce_str = ", ".join(f"{k} = {v}" for k, v in sorted(ce.items()))
        print_warning(f"Counterexample found: {{{ce_str}}}")
        print("At this row, all premises evaluate to True, but the conclusion evaluates to False.")

    # 2. Step-by-Step Formal Proof (Rules of Inference)
    print_header("Formal Proof using Rules of Inference")
    proof_found, proof_steps = apply_rules(premises, conclusion)
    if proof_found:
        print_success("Formal deduction completed successfully:")
        for step in proof_steps:
            print(f"  {step}")
        print_info(f"Conclusion '{conclusion}' formally derived.")
    else:
        if val_data["is_valid"]:
            print_info("Argument is semantically valid by truth table.")
            print_info("Formal deduction steps explored:")
            for step in proof_steps:
                print(f"  {step}")
        else:
            print_error("Cannot construct a proof for an invalid argument.")


def compare_equivalence_interactive() -> None:
    """Option 3: Compare two propositional expressions for logical equivalence."""
    print_header("Compare Logical Equivalence")
    expr1_str = prompt_expression("Expression 1: ")
    if not expr1_str:
        return
    try:
        expr1 = parse(expr1_str)
    except ParseError as e:
        print_error(f"Error in Expression 1: {e}")
        return

    expr2_str = prompt_expression("Expression 2: ")
    if not expr2_str:
        return
    try:
        expr2 = parse(expr2_str)
    except ParseError as e:
        print_error(f"Error in Expression 2: {e}")
        return

    print_info(f"Testing equivalence: ({expr1})  <=>  ({expr2})")
    is_equiv = verify_equivalence(expr1, expr2)

    if is_equiv:
        print_success(f"{BOLD}Logically Equivalent: YES{RESET}")
        print("Both expressions evaluate to identical truth values across all possible assignments.")
    else:
        print_error(f"{BOLD}Logically Equivalent: NO{RESET}")
        # Find differing assignment
        from truth_table import evaluate, get_variables
        import itertools
        all_vars = sorted(list(set(get_variables(expr1)) | set(get_variables(expr2))))
        diff_found = None
        for tvs in itertools.product([True, False], repeat=len(all_vars)):
            asgn = dict(zip(all_vars, tvs))
            if evaluate(expr1, asgn) != evaluate(expr2, asgn):
                diff_found = asgn
                break
        if diff_found:
            diff_str = ", ".join(f"{k} = {v}" for k, v in sorted(diff_found.items()))
            print_warning(f"Distinguishing assignment: {{{diff_str}}}")
            print(f"  Expression 1 evaluates to: {evaluate(expr1, diff_found)}")
            print(f"  Expression 2 evaluates to: {evaluate(expr2, diff_found)}")


def run_builtin_examples() -> None:
    """Option 4: Run a suite of educational capstone demonstration examples."""
    print_header("Capstone Propositional Calculus Demonstration Examples")

    examples = [
        ("Tautology & Complement Law", "p | ~p"),
        ("Contradiction & Absurdity", "p & ~p"),
        ("Material Implication Equivalence", "p -> q", "~p | q"),
        ("De Morgan's Second Law", "~(p & q)", "~p | ~q"),
        ("Complex Implication Simplification", "(p -> q) & (q -> r)"),
    ]

    for title, *exprs in examples:
        print(f"\n{BOLD}>>> Example: {title}{RESET}")
        if len(exprs) == 1:
            analyse_expression_interactive(exprs[0])
        elif len(exprs) == 2:
            e1 = parse(exprs[0])
            e2 = parse(exprs[1])
            print_info(f"Expression 1: {e1}")
            print_info(f"Expression 2: {e2}")
            equiv = verify_equivalence(e1, e2)
            if equiv:
                print_success(f"Equivalence verified: {e1} <=> {e2}")
            else:
                print_error("Not equivalent.")

    # Argument examples
    print(f"\n{BOLD}>>> Argument Example 1: Modus Tollens{RESET}")
    p1 = parse("p -> q")
    p2 = parse("~q")
    c = parse("~p")
    val = is_valid([p1, p2], c)
    print_argument_table([p1, p2], c, val)
    found, steps = apply_rules([p1, p2], c)
    for s in steps:
        print(f"  {s}")

    print(f"\n{BOLD}>>> Argument Example 2: Fallacy of Affirming the Consequent{RESET}")
    f1 = parse("p -> q")
    f2 = parse("q")
    fc = parse("p")
    fval = is_valid([f1, f2], fc)
    print_argument_table([f1, f2], fc, fval)
    print_warning(f"Counterexample: {fval['counterexample']}")


def main() -> None:
    """Main CLI Menu Loop."""
    print_banner(
        "SAT Solver and Logic Validator",
        "Discrete Mathematics Capstone | Unit I: Propositional Calculus"
    )

    while True:
        print(f"\n{BOLD}Main Menu:{RESET}")
        print("  1. Analyse an expression (Truth Table, Steps, CNF, DNF, SAT)")
        print("  2. Check an argument (Premises, Conclusion, Proof / Counterexample)")
        print("  3. Compare two expressions for logical equivalence")
        print("  4. Run built-in examples")
        print("  5. Exit")

        choice = input(f"\n{BOLD}Select an option (1-5): {RESET}").strip()

        if choice == "1":
            analyse_expression_interactive()
        elif choice == "2":
            check_argument_interactive()
        elif choice == "3":
            compare_equivalence_interactive()
        elif choice == "4":
            run_builtin_examples()
        elif choice == "5":
            print(f"\n{GREEN}Thank you for using the SAT Solver and Logic Validator. Goodbye!{RESET}\n")
            sys.exit(0)
        else:
            print_error("Invalid selection. Please enter a number from 1 to 5.")


if __name__ == "__main__":
    main()
