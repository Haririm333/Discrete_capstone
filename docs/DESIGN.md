# StepCheck Design Rationale: Propositional Equivalence via UNSAT & Error-Carried-Forward (ECF)

## 1. Why Unsatisfiability of $\neg(a \leftrightarrow b)$ Is a Sound and Complete Equivalence Check

In StepCheck, verifying whether a student's step formula $b$ follows algebraically from the previous formula $a$ requires testing semantic equivalence:
$$a \equiv b$$

By the definition of propositional semantics, $a \equiv b$ holds if and only if for every truth valuation $\nu : V \to \{T, F\}$ over the variables $V = \text{vars}(a) \cup \text{vars}(b)$:
$$\llbracket a \rrbracket_\nu = \llbracket b \rrbracket_\nu$$

Equivalently, by the truth table of the biconditional ($\leftrightarrow$), $\llbracket a \leftrightarrow b \rrbracket_\nu = T$ for all $\nu$. Negating this statement yields:
$$\neg\bigl(\forall \nu,\ \llbracket a \leftrightarrow b \rrbracket_\nu = T\bigr) \iff \exists \nu,\ \llbracket \neg(a \leftrightarrow b) \rrbracket_\nu = T$$

Therefore:
1. **Soundness:** If $\neg(a \leftrightarrow b)$ is **unsatisfiable** (UNSAT)—meaning `normal_forms.to_cnf(Not(Iff(a, b)))` passed to `satisfiability.dpll_solve()` returns `None`—then no valuation $\nu$ exists where $a$ and $b$ differ. Thus every valuation gives $\llbracket a \rrbracket_\nu = \llbracket b \rrbracket_\nu$, proving $a \equiv b$.
2. **Completeness & Counterexample Generation:** If $a \not\equiv b$, then at least one valuation $\nu^*$ makes $a$ and $b$ disagree, so $\llbracket \neg(a \leftrightarrow b) \rrbracket_{\nu^*} = T$. Because DPLL is a complete decision procedure for finite propositional CNF formulas, `dpll_solve()` is guaranteed to terminate with a satisfying assignment $\nu^*$—which serves directly as a concrete **counterexample** for the evaluator and student, showing $\llbracket a \rrbracket_{\nu^*} \neq \llbracket b \rrbracket_{\nu^*}$.
3. **Scalability Beyond Truth Tables:** Truth-table enumeration scales strictly as $O(2^n)$ and is capped at 10 variables ($2^{10} = 1024$ rows). Checking UNSAT of $\neg(a \leftrightarrow b)$ via `to_cnf` + `dpll_solve` (unit propagation + pure literal elimination + backtracking) avoids enumerating all $2^n$ rows and enables equivalence verification on formulas exceeding 10 variables.

Similarly, for **deduction proofs** ($\{P_1, \dots, P_n\} \vdash C$), a step $C$ is semantically entailed iff $(P_1 \land \dots \land P_n \land \neg C)$ is UNSAT.

---

## 2. Why Single-Step AST Pattern Rewriting Complements Semantic Equivalence

Semantic equivalence alone cannot distinguish a valid single-law step from a skipped multi-step jump (e.g., jumping directly from $\neg(p \to q)$ to $p \land \neg q$). StepCheck therefore pairs the UNSAT check with `identify_law(before, after)` in `stepcheck/rewrite_rules.py`:
- **Equivalence holds + 1-step law matches** $\implies$ `VALID_JUSTIFIED` (full step marks, plus law-citation check).
- **Equivalence holds + no single law matches** $\implies$ `VALID_UNJUSTIFIED` (configurable partial step credit, default 50%, flagged for evaluator attention).
- **Equivalence fails** $\implies$ `INVALID` (DPLL counterexample + truth-table evidence + `error_classifier.py` fault diagnosis).

---

## 3. Why Error-Carried-Forward (ECF) Marking Is Fair

In manual exam correction, if a student makes a single sign or operator slip on Line 2 (for instance, writing $\neg(\neg p) \lor \neg q$ instead of $\neg(\neg p) \land \neg q$ when applying De Morgan's Law) and then correctly applies Double Negation on Line 3 to obtain $p \lor \neg q$:
- **Without ECF:** Comparing every subsequent line against the original Line 0 ($\neg(p \to q)$) marks Line 2, Line 3, and all remaining lines `INVALID`, penalizing one mistake three or more times.
- **With ECF (`stepcheck/marking.py`):** After the first `INVALID` transition at Line 2, StepCheck updates the verification anchor to the student's own Line 2. Line 3 is verified as $\neg(\neg p) \lor \neg q \equiv p \lor \neg q$ by Double Negation (`VALID_JUSTIFIED`, tagged `[ECF]`). Thus:
  - The student loses the step mark on Line 2 (and `final_answer_marks` if the final expression no longer matches the official key).
  - The student **retains step marks** for every valid mathematical step performed consistently afterward.
  - Every awarded or deducted mark carries an explicit reason string that the human evaluator can inspect and override.
