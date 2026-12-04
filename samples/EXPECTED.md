# StepCheck Sample Scripts — Expected Verdicts

This file documents the expected automated verification verdicts for all seeded scripts in `samples/stepcheck_samples.json`. Automated pytest tests in `tests_stepcheck/test_samples.py` assert these exact verdicts.

## Primary Benchmark Question: `Q_EQ_DEMORGAN` (`~(p -> q) <-> (p & ~q)`)

| Script ID | Student | Description | Expected Step Verdicts | Expected Flags / Diagnostics |
| :--- | :--- | :--- | :--- | :--- |
| `S01_Correct` | Aarav Mehta | Fully correct 3-step proof | Line 1: `VALID_JUSTIFIED` (`Implication Elimination`)<br>Line 2: `VALID_JUSTIFIED` (`De Morgan`)<br>Line 3: `VALID_JUSTIFIED` (`Double Negation`) | `final_matches_key = true`, `ecf_used = false`, `needs_human_review = false`, `total_awarded = 9.0 / 9.0` |
| `S02_Wrong_DeMorgan` | Diya Nair | Wrong De Morgan (forgot to swap `\|` to `&` on line 2), then valid Double Negation on line 3 | Line 1: `VALID_JUSTIFIED` (`Implication Elimination`)<br>Line 2: `INVALID`<br>Line 3: `VALID_JUSTIFIED` (`Double Negation`, `ecf_applied = true`) | `first_error_line = 2`, `mistake_code = demorgan_op_not_swapped`, counterexample present, `ecf_used = true`, `final_matches_key = false` |
| `S03_Skipped_Step` | Rohan Verma | Skipped-step jump directly from `~(p -> q)` to `p & ~q` | Line 1: `VALID_UNJUSTIFIED` | `final_matches_key = true`, `needs_human_review = true`, partial step marks (`50%`) |
| `S04_Wrong_Law_Cited` | Sneha Iyer | Correct formulas, but line 2 cites `Distributive` instead of `De Morgan` | Line 1: `VALID_JUSTIFIED`<br>Line 2: `VALID_JUSTIFIED` (`law_mismatch = true`)<br>Line 3: `VALID_JUSTIFIED` | Line 2 `detected_laws` contains `De Morgan`, `law_mismatch = true`, `needs_human_review = true` |
| `S05_Syntax_Error` | Kabir Rao | Unclosed parenthesis on line 1 (`~(~p \| q`) | Line 1: `UNPARSEABLE`<br>Line 2: `VALID_UNJUSTIFIED` (compared to start) | Line 1 `parse_error_col = 2`, `needs_human_review = true` |

## Additional Question Type Samples

| Script ID | Question ID | Type | Expected Verdicts |
| :--- | :--- | :--- | :--- |
| `S06_Set_DeMorgan_Correct` | `Q_SET_DEMORGAN` | `set_identity` | Line 1: `VALID_JUSTIFIED` (`Given`), Line 2: `VALID_JUSTIFIED` (`De Morgan`), `final_matches_key = true`, `total_awarded = 9.0` |
| `S07_Deduction_Correct` | `Q_DED_SYLLOGISM` | `deduction_proof` | Lines 1-3: `VALID_JUSTIFIED` (`Premise`), Line 4: `VALID_JUSTIFIED` (`Hypothetical Syllogism`), Line 5: `VALID_JUSTIFIED` (`Modus Ponens`), `final_matches_key = true`, `total_awarded = 9.0` |
| `S08_CNF_Steps_Correct` | `Q_CNF_CONV` | `normal_form_steps` | Line 1: `VALID_JUSTIFIED` (`Implication Elimination`), Line 2: `VALID_JUSTIFIED` (`Distributive`), `final_matches_key = true`, `total_awarded = 9.0` |
| `S09_Bool_Simp_Correct` | `Q_BOOL_SIMP` | `boolean_algebra` | Lines 1-4: `VALID_JUSTIFIED` (`De Morgan`, `Associative`, `Idempotent`, `De Morgan`), `final_matches_key = true`, `total_awarded = 9.0` |
