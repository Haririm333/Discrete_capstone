"""
tests.py - Comprehensive Unit Tests for SAT Solver and Logic Validator.

Covers all required specifications:
  - p | ~p is a Tautology
  - p & ~p is a Contradiction
  - p -> q is equivalent to ~p | q
  - ~(p & q) is equivalent to ~p | ~q (De Morgan)
  - Modus Ponens (p -> q, p therefore q) is Valid
  - Modus Tollens (p -> q, ~q therefore ~p) is Valid
  - Fallacy of affirming the conclusion (p -> q, q therefore p) is Invalid, with counterexample
  - CNF and DNF outputs are equivalent to the original for 5 sample expressions
  - Parser rejects "(p & q", "p &", and "" without crashing
  - Multi-letter variables and operator aliases
  - DPLL correctness and safety checks
"""

import sys
import unittest

from argument_checker import apply_rules, is_valid
from expr_parser import And, Implies, Node, Not, Or, ParseError, Var, parse
from normal_forms import to_cnf, to_dnf, verify_equivalence
from satisfiability import classify, dpll_solve, find_assignment
from simplifier import simplify
from truth_table import generate_table, get_subexpressions, get_variables


class TestPropositionalLogic(unittest.TestCase):
    """Test suite for Propositional Logic AST, Parser, Tables, and Solver."""

    def test_tautology_classification(self):
        """Test that p | ~p is classified as a Tautology."""
        expr = parse("p | ~p")
        self.assertEqual(classify(expr), "Tautology")

    def test_contradiction_classification(self):
        """Test that p & ~p is classified as a Contradiction."""
        expr = parse("p & ~p")
        self.assertEqual(classify(expr), "Contradiction")
        self.assertIsNone(find_assignment(expr))
        self.assertIsNone(dpll_solve(expr))

    def test_material_implication_equivalence(self):
        """Test that p -> q is equivalent to ~p | q."""
        e1 = parse("p -> q")
        e2 = parse("~p | q")
        self.assertTrue(verify_equivalence(e1, e2))

    def test_demorgan_law_equivalence(self):
        """Test that ~(p & q) is equivalent to ~p | ~q (De Morgan)."""
        e1 = parse("~(p & q)")
        e2 = parse("~p | ~q")
        self.assertTrue(verify_equivalence(e1, e2))

    def test_modus_ponens_validity(self):
        """Test that Modus Ponens (p -> q, p therefore q) is Valid."""
        p1 = parse("p -> q")
        p2 = parse("p")
        concl = parse("q")

        res = is_valid([p1, p2], concl)
        self.assertTrue(res["is_valid"])
        self.assertIsNone(res["counterexample"])

        proof_found, steps = apply_rules([p1, p2], concl)
        self.assertTrue(proof_found)
        self.assertTrue(any("Modus Ponens" in s.rule_name for s in steps))

    def test_modus_tollens_validity(self):
        """Test that Modus Tollens (p -> q, ~q therefore ~p) is Valid."""
        p1 = parse("p -> q")
        p2 = parse("~q")
        concl = parse("~p")

        res = is_valid([p1, p2], concl)
        self.assertTrue(res["is_valid"])
        self.assertIsNone(res["counterexample"])

        proof_found, steps = apply_rules([p1, p2], concl)
        self.assertTrue(proof_found)
        self.assertTrue(any("Modus Tollens" in s.rule_name for s in steps))

    def test_fallacy_affirming_conclusion(self):
        """
        Test that affirming the conclusion (p -> q, q therefore p) is Invalid,
        and produces the counterexample {p: False, q: True}.
        """
        p1 = parse("p -> q")
        p2 = parse("q")
        concl = parse("p")

        res = is_valid([p1, p2], concl)
        self.assertFalse(res["is_valid"])
        self.assertIsNotNone(res["counterexample"])
        self.assertEqual(res["counterexample"], {"p": False, "q": True})

    def test_cnf_dnf_equivalence_on_sample_expressions(self):
        """Test that CNF and DNF outputs are equivalent to the original for 5 sample expressions."""
        samples = [
            "p -> (q & r)",
            "(p | q) -> (r | s)",
            "~(p <-> (q | r))",
            "(a & b) | (c & ~d)",
            "(p -> q) <-> (~q -> ~p)",
        ]

        for s in samples:
            expr = parse(s)
            cnf_expr = to_cnf(expr)
            dnf_expr = to_dnf(expr)

            self.assertTrue(
                verify_equivalence(expr, cnf_expr),
                f"CNF equivalence failed for '{s}': CNF was {cnf_expr}"
            )
            self.assertTrue(
                verify_equivalence(expr, dnf_expr),
                f"DNF equivalence failed for '{s}': DNF was {dnf_expr}"
            )

    def test_parser_syntax_error_handling(self):
        """Test that parser cleanly rejects invalid input without crashing."""
        invalid_inputs = [
            "(p & q",       # unclosed parenthesis
            "p &",          # unexpected end of expression
            "",             # empty string
            "   ",          # whitespace only
            "p & @ q",      # unknown symbol
            "p q",          # missing operator
            "& p",          # missing left operand
        ]

        for text in invalid_inputs:
            with self.assertRaises(ParseError, msg=f"Should have raised ParseError for '{text}'"):
                parse(text)

    def test_multi_letter_variables_and_aliases(self):
        """Test support for multi-letter variables and operator aliases."""
        e1 = parse("rain -> wet")
        self.assertEqual(sorted(list(get_variables(e1))), ["rain", "wet"])

        # ! alias for NOT, ^ alias for AND, v with spaces alias for OR
        e2 = parse("!p ^ (q v r)")
        self.assertEqual(str(e2), "~p & (q | r)")

    def test_truth_table_subexpressions(self):
        """Test that intermediate sub-expressions are extracted when <= 4 variables."""
        expr = parse("(p -> q) & r")
        subs = get_subexpressions(expr)
        sub_strs = [str(s) for s in subs]
        self.assertIn("p -> q", sub_strs)

        data = generate_table(expr)
        self.assertEqual(len(data["variables"]), 3)
        self.assertEqual(len(data["rows"]), 8)

    def test_simplification_steps(self):
        """Test that simplifier records informative transformation steps."""
        expr = parse("~~(p & q)")
        steps = simplify(expr)
        self.assertGreater(len(steps), 0)
        final_expr = steps[-1][1]
        self.assertEqual(str(final_expr), "p & q")

    def test_variable_safety_limit(self):
        """Test that truth table generator refuses more than 10 variables politely."""
        eleven_vars = "v1 & v2 & v3 & v4 & v5 & v6 & v7 & v8 & v9 & v10 & v11"
        expr = parse(eleven_vars)
        data = generate_table(expr)
        self.assertIsNotNone(data.get("error"))


if __name__ == "__main__":
    unittest.main()
