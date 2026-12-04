# StepCheck — Automated Exam Script Step Verifier
*(Built on `sat_logic_validator` — Discrete Mathematics Capstone, Unit I: Propositional Calculus, Normal Forms, SAT, and Argument Validity)*

StepCheck helps mathematics evaluators correct exam answer scripts by verifying **every step** of a student's working using formal logic—detecting the exact rewrite law applied, flagging citation mismatches, diagnosing invalid steps with DPLL counterexamples and mistake classification, and proposing rubric marks with **Error-Carried-Forward (ECF)**.

---

## Architecture Diagram

```text
+------------------------------------------------------------------------+
|                Frontend (React + Vite + Tailwind CSS)                  |
|  Class Dashboard | Script Review (Timeline + Overrides) | Script Input |
|  & Batch Grade   | Question & Rubric Builder                           |
+-----------------------------------+------------------------------------+
                                    | REST JSON / CSV / PDF (/api/*)
                                    v
+------------------------------------------------------------------------+
|                  Backend (FastAPI + SQLAlchemy / SQLite)               |
|  backend/main.py   |   backend/database.py   |   backend/pdf_export.py |
+-----------------------------------+------------------------------------+
                                    |
                                    v
+------------------------------------------------------------------------+
|                       StepCheck Engine (stepcheck/)                    |
|  step_checker.py   (UNSAT equivalence, deduction entailment, chains)   |
|  rewrite_rules.py  (14 bidirectional AST laws + identify_law)          |
|  error_classifier.py (De Morgan, converse/inverse, distribution, etc.) |
|  marking.py        (Step/Method/Final/Presentation + ECF + Overrides)  |
|  set_translator.py (Set identities & Boolean algebra -> Prop Logic)    |
+-----------------------------------+------------------------------------+
                                    | Imports (unmodified existing files)
                                    v
+------------------------------------------------------------------------+
|              Core Engine (sat_logic_validator root modules)            |
|  expr_parser.py | truth_table.py | simplifier.py                       |
|  normal_forms.py | satisfiability.py | argument_checker.py             |
+------------------------------------------------------------------------+
```

---

## Setup & Running StepCheck (Two Commands)

### Prerequisites
- Python 3.10+ (`fastapi`, `uvicorn`, `sqlalchemy`, `pydantic`, `pytest`, `httpx`)
- Node.js 18+ (`cd frontend && npm install`, or `npm.cmd install` on Windows PowerShell)

### Command 1 — Start the FastAPI Backend
```bash
uvicorn backend.main:app --reload --port 8000
```
On first run, `samples/stepcheck_samples.json` is loaded automatically into SQLite (`backend/stepcheck.db`), seeding 5 questions and 9 graded scripts (including the 5 benchmark scripts for `~(p -> q) <-> (p & ~q)`).

### Command 2 — Start the React Frontend
```bash
cd frontend && npm run dev
```
*(On Windows PowerShell if `npm.ps1` is blocked by execution policy, use `cd frontend; npm.cmd run dev`.)*

Open **`http://localhost:5173`** in your browser.

---

## Running All Tests & Benchmark

1. **Original CLI Engine Tests (13 tests — unmodified `tests.py`):**
   ```bash
   python -m unittest -v
   ```
2. **StepCheck Pytest Suite & 100-Script Benchmark:**
   ```bash
   pytest tests_stepcheck -v -s
   ```

---

## Design Documentation
See [`docs/DESIGN.md`](docs/DESIGN.md) for the mathematical proof of why UNSAT of $\neg(a \leftrightarrow b)$ is a sound and complete equivalence check and why Error-Carried-Forward (ECF) marking is fair.
