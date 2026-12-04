# SAT Solver and Logic Validator Using Propositional Calculus and Normal Forms

**Context:** Discrete Mathematics Capstone Project — Unit I: Propositional Calculus and Formal Logic  
**Environment:** Python 3.10.11 (Pure Python standard library only; zero external runtime dependencies; tested with `unittest`)  
**Workspace:** `sat_logic_validator/`

---

## 1. Project Overview & Architecture

This project implements a propositional logic formal engine, truth-table analyzer, algebraic simplifier, CNF/DNF converter, DPLL SAT solver, and automated argument validator / natural deduction theorem prover.

### Project File Structure

| File | Lines | Purpose & Key Symbols |
| :--- | :---: | :--- |
| `expr_parser.py` | 447 | Lexical tokenizer (`tokenize`, `Token`), AST node hierarchy (`Node`, `Const`, `Var`, `Not`, `And`, `Or`, `Implies`, `Iff`), error reporting (`ParseError`), and recursive-descent parser (`Parser`, `parse`). |
| `truth_table.py` | 199 | Variable extraction (`get_variables`), recursive AST evaluator (`evaluate`), bottom-up sub-expression extractor (`get_subexpressions`), truth-table builder (`generate_table`), and formatted table printer (`print_table`). |
| `simplifier.py` | 241 | Equivalence transformations (`eliminate_iff`, `eliminate_implications`, `apply_demorgan`, `remove_double_negation`, `apply_constant_and_idempotence`) and step-by-step driver (`simplify`). |
| `normal_forms.py` | 304 | Negation Normal Form (`to_nnf`), Conjunctive Normal Form (`to_cnf`, `_distribute_or_over_and`), Disjunctive Normal Form (`to_dnf`, `_distribute_and_over_or`), clause extraction (`get_clauses`, `print_clause_form`), and truth-table equivalence verification (`verify_equivalence`). |
| `satisfiability.py` | 200 | Formula classifier (`classify`), brute-force model finders (`find_assignment`, `find_all_assignments`), and Davis–Putnam–Logemann–Loveland SAT solver (`dpll_solve`). |
| `argument_checker.py` | 247 | Semantic truth-table argument validator (`is_valid`), proof step data structure (`DeductionStep`), and forward-chaining natural deduction engine (`apply_rules`). |
| `utils.py` | 150 | Terminal display helpers (`print_banner`, `print_header`, `print_success`, `print_error`, `print_warning`, `print_info`), ASCII table formatter (`format_table`), and argument truth-table printer (`print_argument_table`). Respects `NO_COLOR`. |
| `main.py` | 309 | Menu-driven interactive CLI (`main`, `analyse_expression_interactive`, `check_argument_interactive`, `compare_equivalence_interactive`, `run_builtin_examples`). |
| `tests.py` | 175 | Automated `unittest` suite (`TestPropositionalLogic`) with 13 test methods. |

---

## 2. Core Algorithms & Implementation Details

### 2.1 Expression Parser & Abstract Syntax Tree (`expr_parser.py`)
- **No `eval()`:** Uses a custom lexer (`tokenize`) and LL(1) recursive-descent parser (`Parser`) to construct an immutable-style AST of `Node` subclasses (`Const`, `Var`, `Not`, `And`, `Or`, `Implies`, `Iff`).
- **Operator Precedence (highest to lowest):**
  1. **NOT** (`~` or `!`) — unary prefix, right-associative (supports chained negations such as `~~p`)
  2. **AND** (`&` or `^`) — left-associative
  3. **OR** (`|` or `v` when surrounded by whitespace) — left-associative
  4. **Conditional / Implication** (`->`) — right-associative (`p -> q -> r` parses as `p -> (q -> r)`)
  5. **Biconditional** (`<->`) — lowest precedence, left-associative loop
  6. **Grouping** (`(` and `)`) and constants (`True`/`true`/`1`, `False`/`false`/`0`)
- **Disambiguation of `v`:** `v`/`V` is tokenized as `OR` only when preceded and followed by whitespace, allowing multi-character variable names like `rain` or `wet` without collision.
- **Error Handling:** Raises `ParseError(message, position)` reporting 1-based column indices for empty input, unexpected characters, unmatched parentheses, or missing operands.

### 2.2 Truth Table Construction & Evaluation (`truth_table.py`)
- **`evaluate(expr, assignment)`:** Recursively evaluates the AST (`Implies` as `(not val_left) or val_right`, `Iff` as `val_left == val_right`).
- **`get_subexpressions(expr)`:** Performs a deduplicated post-order (bottom-up) AST traversal excluding bare `Var` nodes and the root expression itself. Intermediate sub-expression columns are included automatically in `generate_table` whenever `len(variables) <= 4`.
- **Combinatorial Generation & Safety Guard:** Enumerates `itertools.product([True, False], repeat=len(variables))` in standard `T`-first, `F`-second order. Refuses expressions with `> 10` variables (`2^10 = 1024` row limit) with a warning message rather than exhausting memory.

### 2.3 Logical Simplifier (`simplifier.py`)
- **`simplify(expr)`:** Iteratively applies five equivalence passes (up to 20 iterations until fixed point), recording `(rule_name, resulting_expression)` whenever the AST changes:
  1. Eliminate biconditionals (`<->`): $P \leftrightarrow Q \implies (P \to Q) \land (Q \to P)$
  2. Eliminate implications (`->`): $P \to Q \implies \neg P \lor Q$
  3. Apply De Morgan's laws: $\neg(A \land B) \implies \neg A \lor \neg B$, $\neg(A \lor B) \implies \neg A \land \neg B$
  4. Remove double negations (`~~`): $\neg\neg A \implies A$
  5. Apply constant, identity, idempotence, and complement laws (`A & A => A`, `A | ~A => T`, `A & ~A => F`, etc.)

### 2.4 Normal Form Transformations (`normal_forms.py`)
- **NNF (`to_nnf`):** Eliminates `<->` and `->`, then repeatedly pushes negations inward via `apply_demorgan` and `remove_double_negation` (up to 15 passes until convergence).
- **CNF (`to_cnf`):** Converts NNF via recursive distribution of $\lor$ over $\land$ (`_distribute_or_over_and`), flattens clauses, removes duplicate literals, drops tautological OR-clauses containing complementary literals ($p \lor \neg p$), and deduplicates clauses canonically.
- **DNF (`to_dnf`):** Converts NNF via recursive distribution of $\land$ over $\lor$ (`_distribute_and_over_or`), flattens terms, removes duplicate literals, drops contradictory AND-terms containing complementary literals ($p \land \neg p$), and deduplicates terms.
- **Equivalence Verification (`verify_equivalence`):** Compares truth values of the original expression and the transformed normal form across all $2^n$ assignments (`"Verified equivalent (truth table comparison passed)"`).

### 2.5 Satisfiability & DPLL SAT Solver (`satisfiability.py`)
- **`classify(expr)`:** Evaluates all $2^n$ assignments with early exit as soon as both `True` and `False` outputs are observed, returning `"Tautology"`, `"Contradiction"`, or `"Satisfiable (contingency)"`.
- **`find_assignment(expr)` / `find_all_assignments(expr)`:** Returns the first satisfying model or all satisfying models.
- **`dpll_solve(expr)`:** Converts the expression to CNF clause sets (`to_cnf` + `get_clauses`) and runs recursive DPLL with:
  1. Empty clause set $\to$ SAT (remaining unassigned variables filled with `True`)
  2. Empty clause present $\to$ UNSAT / backtrack
  3. **Unit Propagation** (clauses of length 1)
  4. **Pure Literal Elimination** (literals appearing with only one polarity)
  5. **Backtracking Branch Search** (`True` branch, then `False` branch)

### 2.6 Argument Validity & Natural Deduction (`argument_checker.py`)
- **Semantic Validity (`is_valid`):** Evaluates all premises $P_1, \dots, P_n$ and conclusion $C$ across all $2^k$ variable assignments (safety limit: 10 variables). Tracks **critical rows** where all premises are `True`; if any critical row makes $C$ `False`, records the first such row as an explicit `counterexample` and marks the argument invalid.
- **Natural Deduction Engine (`apply_rules`):** Forward-chaining inference search (capped at 40 steps) deriving new formulas from the premises and citing line numbers via:
  - **Simplification (`Simplification`)**: $P \land Q \vdash P, Q$
  - **Double Negation (`Double Negation`)**: $\neg\neg P \vdash P$
  - **Modus Ponens (`Modus Ponens`)**: $P \to Q, P \vdash Q$
  - **Modus Tollens (`Modus Tollens`)**: $P \to Q, \neg Q \vdash \neg P$
  - **Hypothetical Syllogism (`Hypothetical Syllogism`)**: $P \to Q, Q \to R \vdash P \to R$
  - **Disjunctive Syllogism (`Disjunctive Syllogism`)**: $P \lor Q, \neg P \vdash Q$ (and symmetric $\neg Q \vdash P$)
  - **Conjunction (`Conjunction`)**: $P, Q \vdash P \land Q$ (when target conclusion is an `And`)

---

## 3. Real Captured Tool Outputs

All outputs below were captured verbatim from running the unmodified tool with `NO_COLOR=1`.

### 3.1 Expression Analysis: `(p -> q) & p` (`fig10_formula_output.png`)

```text
[ ANALYSE PROPOSITIONAL LOGIC EXPRESSION ]
---------------------------------------------------------------------------
[INFO] Operators: NOT (~ or !), AND (& or ^), OR (| or v), ->, <->. Variables: p, q, etc.
Expression: (p -> q) & p
[INFO] Parsed Expression AST: (p -> q) & p
[INFO] Standard Notation    : (p -> q) & p

[ 1. TRUTH TABLE ]
---------------------------------------------------------------------------
Truth Table for: (p -> q) & p
Variables: 2 | Rows: 4

 p  |  q  | p -> q | (p -> q) & p
----+-----+--------+-------------
 T  |  T  |   T    |      T      
 T  |  F  |   F    |      F      
 F  |  T  |   T    |      F      
 F  |  F  |   T    |      F      

[ 2. LOGICAL SIMPLIFICATION STEPS ]
---------------------------------------------------------------------------
  Step 1: Eliminate implications (->)                      => (~p | q) & p

[ 3. CONJUNCTIVE NORMAL FORM (CNF) ]
---------------------------------------------------------------------------
--- Conjunctive Normal Form (CNF) ---
Expression : (~p | q) & p
Clause Set : { {~p, q}, {p} }
Status     : Verified equivalent (truth table comparison passed)

[ 4. DISJUNCTIVE NORMAL FORM (DNF) ]
---------------------------------------------------------------------------
--- Disjunctive Normal Form (DNF) ---
Expression : q & p
Clause Set : { {q, p} }
Status     : Verified equivalent (truth table comparison passed)

[ 5. SATISFIABILITY & CLASSIFICATION ]
---------------------------------------------------------------------------
Classification: Satisfiable (contingency) (Depends on variable assignments)
Satisfying Assignment (Sample Model): {p = True, q = True}
DPLL Solver Result                  : {p = True, q = True}
Total Satisfying Models             : 1
```

### 3.2 Argument Validity & Deduction Proof (`fig11_a.png` & `fig11_b.png`)

#### Valid Argument — Modus Ponens: $p \to q, p \vdash q$
```text
[ ARGUMENT VALIDITY & PROOF CHECKER ]
---------------------------------------------------------------------------
[INFO] Enter premises one per line. Press ENTER on an empty line when finished.
Premise 1 (or press Enter to finish): p -> q
Premise 2 (or press Enter to finish): p
Premise 3 (or press Enter to finish): 
Conclusion: q

[ TRUTH TABLE EVIDENCE ]
---------------------------------------------------------------------------
 p  |  q  |  P1: p -> q  |  P2: p  |  C: q  |     Row Status    
----+-----+--------------+---------+--------+-------------------
 T  |  T  |      T       |    T    |   T    |  CRITICAL (Valid) 
 T  |  F  |      F       |    T    |   F    |    Non-critical   
 F  |  T  |      T       |    F    |   T    |    Non-critical   
 F  |  F  |      T       |    F    |   F    |    Non-critical   
[OK] The argument is VALID.
[INFO] Verified across 1 critical row(s) where all premises are True.

[ FORMAL PROOF USING RULES OF INFERENCE ]
---------------------------------------------------------------------------
[OK] Formal deduction completed successfully:
  Step 1: p -> q [Premise]
  Step 2: p [Premise]
  Step 3: q [By Modus Ponens on (1), (2)]
[INFO] Conclusion 'q' formally derived.
```

#### Invalid Argument — Fallacy of Affirming the Consequent: $p \to q, q \vdash p$
```text
[ ARGUMENT VALIDITY & PROOF CHECKER ]
---------------------------------------------------------------------------
[INFO] Enter premises one per line. Press ENTER on an empty line when finished.
Premise 1 (or press Enter to finish): p -> q
Premise 2 (or press Enter to finish): q
Premise 3 (or press Enter to finish): 
Conclusion: p

[ TRUTH TABLE EVIDENCE ]
---------------------------------------------------------------------------
 p  |  q  |  P1: p -> q  |  P2: q  |  C: p  |     Row Status    
----+-----+--------------+---------+--------+-------------------
 T  |  T  |      T       |    T    |   T    |  CRITICAL (Valid) 
 T  |  F  |      F       |    F    |   T    |    Non-critical   
 F  |  T  |      T       |    T    |   F    |   COUNTEREXAMPLE  
 F  |  F  |      T       |    F    |   F    |    Non-critical   
[ERROR] The argument is INVALID.
[WARNING] Counterexample found: {p = False, q = True}
At this row, all premises evaluate to True, but the conclusion evaluates to False.

[ FORMAL PROOF USING RULES OF INFERENCE ]
---------------------------------------------------------------------------
[ERROR] Cannot construct a proof for an invalid argument.
```

### 3.3 Unit Test Suite Execution (`appendix_C2_unittest.png`)

Command: `python -m unittest -v`

```text
> python -m unittest -v
test_cnf_dnf_equivalence_on_sample_expressions (tests.TestPropositionalLogic)
Test that CNF and DNF outputs are equivalent to the original for 5 sample expressions. ... ok
test_contradiction_classification (tests.TestPropositionalLogic)
Test that p & ~p is classified as a Contradiction. ... ok
test_demorgan_law_equivalence (tests.TestPropositionalLogic)
Test that ~(p & q) is equivalent to ~p | ~q (De Morgan). ... ok
test_fallacy_affirming_conclusion (tests.TestPropositionalLogic)
Test that affirming the conclusion (p -> q, q therefore p) is Invalid, ... ok
test_material_implication_equivalence (tests.TestPropositionalLogic)
Test that p -> q is equivalent to ~p | q. ... ok
test_modus_ponens_validity (tests.TestPropositionalLogic)
Test that Modus Ponens (p -> q, p therefore q) is Valid. ... ok
test_modus_tollens_validity (tests.TestPropositionalLogic)
Test that Modus Tollens (p -> q, ~q therefore ~p) is Valid. ... ok
test_multi_letter_variables_and_aliases (tests.TestPropositionalLogic)
Test support for multi-letter variables and operator aliases. ... ok
test_parser_syntax_error_handling (tests.TestPropositionalLogic)
Test that parser cleanly rejects invalid input without crashing. ... ok
test_simplification_steps (tests.TestPropositionalLogic)
Test that simplifier records informative transformation steps. ... ok
test_tautology_classification (tests.TestPropositionalLogic)
Test that p | ~p is classified as a Tautology. ... ok
test_truth_table_subexpressions (tests.TestPropositionalLogic)
Test that intermediate sub-expressions are extracted when <= 4 variables. ... ok
test_variable_safety_limit (tests.TestPropositionalLogic)
Test that truth table generator refuses more than 10 variables politely. ... ok

----------------------------------------------------------------------
Ran 13 tests in 0.013s

OK
```

---

## 4. 14-Case Verification Results (`test_results.md`)

Executed via `python report_assets/run_verification.py`:

| ID | Input (Math) | Tool Syntax Used | Expected Result | Actual Result | Assignment or Counterexample Reported | Match |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| **T1** | $p \lor \neg p$ | `p \| ~p` | Tautology | Tautology | `p=T` | yes |
| **T2** | $p \land \neg p$ | `p & ~p` | Contradiction | Contradiction | `None` | yes |
| **T3** | $p \to q, p \vdash q$ | `p -> q`, `p` $\therefore$ `q` | Valid | Valid | `None (no counterexample)` | yes |
| **T4** | $p \to q, q \vdash p$ | `p -> q`, `q` $\therefore$ `p` | Invalid, counterexample p=F, q=T | Invalid | `counterexample p=F, q=T` | yes |
| **T5** | $p \to q, \neg q \vdash \neg p$ | `p -> q`, `~q` $\therefore$ `~p` | Valid | Valid | `None (no counterexample)` | yes |
| **T6** | $p \to q, q \to r \vdash p \to r$ | `p -> q`, `q -> r` $\therefore$ `p -> r` | Valid | Valid | `None (no counterexample)` | yes |
| **T7** | $p \lor q, \neg p \vdash q$ | `p \| q`, `~p` $\therefore$ `q` | Valid | Valid | `None (no counterexample)` | yes |
| **T8** | $p \to q, \neg p \vdash \neg q$ | `p -> q`, `~p` $\therefore$ `~q` | Invalid, counterexample p=F, q=T | Invalid | `counterexample p=F, q=T` | yes |
| **T9** | $\neg(p \land q) \leftrightarrow (\neg p \lor \neg q)$ | `~(p & q) <-> (~p \| ~q)` | Tautology | Tautology | `p=T, q=T` | yes |
| **T10** | $p \to (q \to p)$ | `p -> (q -> p)` | Tautology | Tautology | `p=T, q=T` | yes |
| **T11** | $(p \to q) \land p \land \neg q$ | `(p -> q) & p & ~q` | Contradiction | Contradiction | `None` | yes |
| **T12** | $(p \lor q) \land \neg p$ | `(p \| q) & ~p` | Satisfiable, e.g. p=F, q=T | Satisfiable (contingency) | `p=F, q=T` ($(F \lor T) \land T = T$) | yes |
| **T13** | $p \leftrightarrow q$ | `p <-> q` | Satisfiable, e.g. p=T, q=T | Satisfiable (contingency) | `p=T, q=T` ($T \leftrightarrow T = T$) | yes |
| **T14** | $(p \to q) \land p$ | `(p -> q) & p` | Satisfiable, e.g. p=T, q=T | Satisfiable (contingency) | `p=T, q=T` ($(T \to T) \land T = T$) | yes |

**Mismatches:** 0 (All 14 cases matched expected results and satisfying assignments were verified with `evaluate()`).

---

## 5. Report Assets & Formatting Summary

All report figures were rendered using `report_assets/render.py` (Pillow, `DejaVu Sans Mono`, pure black text on pure white background, 1 px black border, 200 DPI, split into $\le 40$-line chunks where needed):

- **Driver & Helper Scripts (`report_assets/`):**
  - `render.py`: Text-to-PNG renderer.
  - `driver_capture.py`: Captures real CLI outputs (`formula_output.txt`, `argument_output_a.txt`, `argument_output_b.txt`, `argument_output.txt`, `unittest_output.txt`).
  - `run_verification.py`: Runs the 14-case verification suite.
  - `generate_all_images.py`: Batch-renders all figures.
- **Plain-Text Code Appendices (`report_assets/New folder/`):**
  - `appendix_A1_parser_tree.txt` (`expr_parser.py`)
  - `appendix_A2_truthtable_normalforms.txt` (`truth_table.py` + `normal_forms.py`)
  - `appendix_A3_sat_argument.txt` (`satisfiability.py` + `argument_checker.py`)
  - `test_results.md`
- **Code Figures (split into $\le 40$-line PNGs across `report_assets/` and `report_assets/New folder/`):**
  - `fig7_parser_code.png` and `fig7_a.png`..`fig7_l.png` (`fig7_parser_code_a.png`..`l.png`)
  - `fig8_truthtable_normalforms_code.png` and `fig8_a.png`..`fig8_m.png` (`fig8_truthtable_normalforms_code_a.png`..`m.png`)
  - `fig9_sat_argument_code.png` and `fig9_a.png`..`fig9_l.png` (`fig9_sat_argument_code_a.png`..`l.png`)
- **Output Figures (`report_assets/New folder/`):**
  - `fig10_formula_output.png` (and 40-line split `fig10_a.png`, `fig10_b.png`)
  - `fig11_argument_output.png` (and individual `fig11_a.png`, `fig11_b.png`)
  - `appendix_C2_unittest.png`

---

## 6. Notes & Observations for Report Writing

- **No tool modifications were made:** All core `.py` source files and `tests.py` remain untouched.
- **No failures or discrepancies:** All 13 unit tests pass (`OK`) and all 14 verification cases match theoretical propositional logic expectations.
- **Design Tradeoffs Worth Highlighting in the Report:**
  1. **AST vs. `eval()`:** Building an explicit AST enables algebraic transformations (NNF, CNF, DNF), sub-expression tracking, and rule-of-inference pattern matching, while eliminating code injection risks.
  2. **Combinatorial Guard:** Truth-table and semantic validity routines enforce a 10-variable cap ($2^{10} = 1024$ rows) to prevent exponential blowup.
  3. **DPLL vs. Brute-Force Table:** While `classify()` uses truth-table enumeration to distinguish tautologies from contingencies, `dpll_solve()` operates directly on CNF clause sets using unit propagation and pure literal elimination.
  4. **Forward-Chaining Proof Bounds:** `apply_rules()` searches up to 40 derived steps using 7 classical inference rules (Simplification, Double Negation, Modus Ponens, Modus Tollens, Hypothetical Syllogism, Disjunctive Syllogism, Conjunction). If a semantically valid argument requires rules outside this set (e.g., Proof by Contradiction / Conditional Proof), `main.py` falls back gracefully to reporting semantic validity via truth table alongside the explored deduction steps.
