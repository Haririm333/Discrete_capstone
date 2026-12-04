"""
stepcheck/rewrite_rules.py - Bidirectional Propositional Logic Rewrite Rules & Law Identifier.

Implements single-step AST pattern-rewrite rules in both directions for:
  1. De Morgan
  2. Double Negation
  3. Implication Elimination
  4. Biconditional Elimination
  5. Distributive (AND over OR, OR over AND)
  6. Associative (AND, OR)
  7. Commutative (AND, OR, IFF)
  8. Absorption
  9. Idempotent
 10. Identity
 11. Domination
 12. Complement
 13. Contrapositive
 14. Exportation

Provides identify_law(before, after) which searches every subtree position of `before`
and returns all laws that transform `before` into `after` in ONE rule application.
"""

import os
import re
import sys
from typing import Callable, Dict, List, Optional, Tuple

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import And, Const, Iff, Implies, Node, Not, Or

RewriteFn = Callable[[Node], List[Node]]


def _rebuild_children(node: Node, children: List[Node]) -> Node:
    if isinstance(node, Not):
        return Not(children[0])
    if isinstance(node, And):
        return And(children[0], children[1])
    if isinstance(node, Or):
        return Or(children[0], children[1])
    if isinstance(node, Implies):
        return Implies(children[0], children[1])
    if isinstance(node, Iff):
        return Iff(children[0], children[1])
    return node


def _get_children(node: Node) -> List[Node]:
    if isinstance(node, Not):
        return [node.operand]
    if isinstance(node, (And, Or, Implies, Iff)):
        return [node.left, node.right]
    return []


# =============================================================================
# Individual Bidirectional Law Rewriters (return all 1-step transforms at root)
# =============================================================================

def _rw_demorgan(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: ~(A & B) -> ~A | ~B ; ~(A | B) -> ~A & ~B
    if isinstance(node, Not):
        inner = node.operand
        if isinstance(inner, And):
            out.append(Or(Not(inner.left), Not(inner.right)))
        elif isinstance(inner, Or):
            out.append(And(Not(inner.left), Not(inner.right)))
    # Reverse: ~A | ~B -> ~(A & B) ; ~A & ~B -> ~(A | B)
    if isinstance(node, Or) and isinstance(node.left, Not) and isinstance(node.right, Not):
        out.append(Not(And(node.left.operand, node.right.operand)))
    if isinstance(node, And) and isinstance(node.left, Not) and isinstance(node.right, Not):
        out.append(Not(Or(node.left.operand, node.right.operand)))
    return out


def _rw_double_negation(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: ~~A -> A
    if isinstance(node, Not) and isinstance(node.operand, Not):
        out.append(node.operand.operand)
    # Reverse: A -> ~~A
    out.append(Not(Not(node)))
    return out


def _rw_implication_elimination(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: (A -> B) -> (~A | B)
    if isinstance(node, Implies):
        out.append(Or(Not(node.left), node.right))
    # Reverse: (~A | B) -> (A -> B), or (B | ~A) -> (A -> B)
    if isinstance(node, Or) and isinstance(node.left, Not):
        out.append(Implies(node.left.operand, node.right))
    return out


def _rw_biconditional_elimination(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: (A <-> B) -> (A -> B) & (B -> A), and disjunctive form (A & B) | (~A & ~B)
    if isinstance(node, Iff):
        a, b = node.left, node.right
        out.append(And(Implies(a, b), Implies(b, a)))
        out.append(Or(And(a, b), And(Not(a), Not(b))))
    # Reverse 1: (A -> B) & (B -> A) -> (A <-> B)
    if isinstance(node, And) and isinstance(node.left, Implies) and isinstance(node.right, Implies):
        l, r = node.left, node.right
        if l.left == r.right and l.right == r.left:
            out.append(Iff(l.left, l.right))
    # Reverse 2: (A & B) | (~A & ~B) -> (A <-> B)
    if isinstance(node, Or) and isinstance(node.left, And) and isinstance(node.right, And):
        l, r = node.left, node.right
        if isinstance(r.left, Not) and isinstance(r.right, Not):
            if r.left.operand == l.left and r.right.operand == l.right:
                out.append(Iff(l.left, l.right))
    return out


def _rw_distributive(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward AND over OR: A & (B | C) -> (A & B) | (A & C)
    if isinstance(node, And):
        if isinstance(node.right, Or):
            a, b, c = node.left, node.right.left, node.right.right
            out.append(Or(And(a, b), And(a, c)))
        if isinstance(node.left, Or):
            b, c, a = node.left.left, node.left.right, node.right
            out.append(Or(And(b, a), And(c, a)))
    # Forward OR over AND: A | (B & C) -> (A | B) & (A | C)
    if isinstance(node, Or):
        if isinstance(node.right, And):
            a, b, c = node.left, node.right.left, node.right.right
            out.append(And(Or(a, b), Or(a, c)))
        if isinstance(node.left, And):
            b, c, a = node.left.left, node.left.right, node.right
            out.append(And(Or(b, a), Or(c, a)))
    # Reverse factoring OR of ANDs: (A & B) | (A & C) -> A & (B | C)
    if isinstance(node, Or) and isinstance(node.left, And) and isinstance(node.right, And):
        l1, l2 = node.left.left, node.left.right
        r1, r2 = node.right.left, node.right.right
        if l1 == r1:
            out.append(And(l1, Or(l2, r2)))
        if l2 == r2:
            out.append(And(Or(l1, r1), l2))
    # Reverse factoring AND of ORs: (A | B) & (A | C) -> A | (B & C)
    if isinstance(node, And) and isinstance(node.left, Or) and isinstance(node.right, Or):
        l1, l2 = node.left.left, node.left.right
        r1, r2 = node.right.left, node.right.right
        if l1 == r1:
            out.append(Or(l1, And(l2, r2)))
        if l2 == r2:
            out.append(Or(And(l1, r1), l2))
    return out


def _rw_associative(node: Node) -> List[Node]:
    out: List[Node] = []
    if isinstance(node, And):
        # (A & B) & C -> A & (B & C)
        if isinstance(node.left, And):
            out.append(And(node.left.left, And(node.left.right, node.right)))
        # A & (B & C) -> (A & B) & C
        if isinstance(node.right, And):
            out.append(And(And(node.left, node.right.left), node.right.right))
    if isinstance(node, Or):
        if isinstance(node.left, Or):
            out.append(Or(node.left.left, Or(node.left.right, node.right)))
        if isinstance(node.right, Or):
            out.append(Or(Or(node.left, node.right.left), node.right.right))
    return out


def _rw_commutative(node: Node) -> List[Node]:
    if isinstance(node, And):
        return [And(node.right, node.left)]
    if isinstance(node, Or):
        return [Or(node.right, node.left)]
    if isinstance(node, Iff):
        return [Iff(node.right, node.left)]
    return []


def _rw_absorption(node: Node) -> List[Node]:
    out: List[Node] = []
    # A | (A & B) -> A ; A | (B & A) -> A ; (A & B) | A -> A ; (B & A) | A -> A
    if isinstance(node, Or):
        if isinstance(node.right, And) and (node.right.left == node.left or node.right.right == node.left):
            out.append(node.left)
        if isinstance(node.left, And) and (node.left.left == node.right or node.left.right == node.right):
            out.append(node.right)
    # A & (A | B) -> A ; etc.
    if isinstance(node, And):
        if isinstance(node.right, Or) and (node.right.left == node.left or node.right.right == node.left):
            out.append(node.left)
        if isinstance(node.left, Or) and (node.left.left == node.right or node.left.right == node.right):
            out.append(node.right)
    return out


def _rw_idempotent(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: A & A -> A ; A | A -> A
    if isinstance(node, (And, Or)) and node.left == node.right:
        out.append(node.left)
    # Reverse: A -> A & A ; A -> A | A
    out.append(And(node, node))
    out.append(Or(node, node))
    return out


def _rw_identity(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: A & True -> A ; True & A -> A ; A | False -> A ; False | A -> A
    if isinstance(node, And):
        if node.right == Const(True):
            out.append(node.left)
        if node.left == Const(True):
            out.append(node.right)
    if isinstance(node, Or):
        if node.right == Const(False):
            out.append(node.left)
        if node.left == Const(False):
            out.append(node.right)
    # Reverse: A -> A & True ; A -> True & A ; A -> A | False ; A -> False | A
    out.append(And(node, Const(True)))
    out.append(And(Const(True), node))
    out.append(Or(node, Const(False)))
    out.append(Or(Const(False), node))
    return out


def _rw_domination(node: Node) -> List[Node]:
    out: List[Node] = []
    # A | True -> True ; True | A -> True
    if isinstance(node, Or) and (node.left == Const(True) or node.right == Const(True)):
        out.append(Const(True))
    # A & False -> False ; False & A -> False
    if isinstance(node, And) and (node.left == Const(False) or node.right == Const(False)):
        out.append(Const(False))
    return out


def _rw_complement(node: Node) -> List[Node]:
    out: List[Node] = []
    # A | ~A -> True ; ~A | A -> True
    if isinstance(node, Or):
        if (isinstance(node.right, Not) and node.right.operand == node.left) or (
            isinstance(node.left, Not) and node.left.operand == node.right
        ):
            out.append(Const(True))
    # A & ~A -> False ; ~A & A -> False
    if isinstance(node, And):
        if (isinstance(node.right, Not) and node.right.operand == node.left) or (
            isinstance(node.left, Not) and node.left.operand == node.right
        ):
            out.append(Const(False))
    return out


def _rw_contrapositive(node: Node) -> List[Node]:
    out: List[Node] = []
    if isinstance(node, Implies):
        # (A -> B) -> (~B -> ~A)
        out.append(Implies(Not(node.right), Not(node.left)))
        # (~B -> ~A) -> (A -> B)
        if isinstance(node.left, Not) and isinstance(node.right, Not):
            out.append(Implies(node.right.operand, node.left.operand))
    return out


def _rw_exportation(node: Node) -> List[Node]:
    out: List[Node] = []
    # Forward: (A & B) -> C  ==>  A -> (B -> C)
    if isinstance(node, Implies) and isinstance(node.left, And):
        out.append(Implies(node.left.left, Implies(node.left.right, node.right)))
    # Reverse: A -> (B -> C)  ==>  (A & B) -> C
    if isinstance(node, Implies) and isinstance(node.right, Implies):
        out.append(Implies(And(node.left, node.right.left), node.right.right))
    return out


RULE_REGISTRY: List[Tuple[str, RewriteFn]] = [
    ("De Morgan", _rw_demorgan),
    ("Double Negation", _rw_double_negation),
    ("Implication Elimination", _rw_implication_elimination),
    ("Biconditional Elimination", _rw_biconditional_elimination),
    ("Distributive", _rw_distributive),
    ("Associative", _rw_associative),
    ("Commutative", _rw_commutative),
    ("Absorption", _rw_absorption),
    ("Idempotent", _rw_idempotent),
    ("Identity", _rw_identity),
    ("Domination", _rw_domination),
    ("Complement", _rw_complement),
    ("Contrapositive", _rw_contrapositive),
    ("Exportation", _rw_exportation),
]

_LAW_ALIASES: Dict[str, str] = {
    "de morgan": "De Morgan",
    "de morgans": "De Morgan",
    "de morgans law": "De Morgan",
    "de morgans laws": "De Morgan",
    "demorgan": "De Morgan",
    "demorgans": "De Morgan",
    "dm": "De Morgan",
    "double negation": "Double Negation",
    "double negation law": "Double Negation",
    "dn": "Double Negation",
    "implication elimination": "Implication Elimination",
    "material implication": "Implication Elimination",
    "implication": "Implication Elimination",
    "conditional elimination": "Implication Elimination",
    "conditional": "Implication Elimination",
    "biconditional elimination": "Biconditional Elimination",
    "biconditional": "Biconditional Elimination",
    "iff elimination": "Biconditional Elimination",
    "distributive": "Distributive",
    "distributive law": "Distributive",
    "distributivity": "Distributive",
    "distribution": "Distributive",
    "associative": "Associative",
    "associative law": "Associative",
    "associativity": "Associative",
    "commutative": "Commutative",
    "commutative law": "Commutative",
    "commutativity": "Commutative",
    "absorption": "Absorption",
    "absorption law": "Absorption",
    "idempotent": "Idempotent",
    "idempotent law": "Idempotent",
    "idempotence": "Idempotent",
    "identity": "Identity",
    "identity law": "Identity",
    "domination": "Domination",
    "domination law": "Domination",
    "complement": "Complement",
    "complement law": "Complement",
    "negation law": "Complement",
    "contrapositive": "Contrapositive",
    "contraposition": "Contrapositive",
    "exportation": "Exportation",
    "exportation law": "Exportation",
}


def list_supported_laws() -> List[str]:
    """Return canonical names of all supported rewrite laws."""
    return [name for name, _ in RULE_REGISTRY]


def normalize_law_name(cited: Optional[str]) -> Optional[str]:
    """Normalize a student-cited law string to a canonical law name (or None if unrecognized)."""
    if not cited or not str(cited).strip():
        return None
    cleaned = re.sub(r"[^a-z0-9\s]", "", str(cited).strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    return _LAW_ALIASES.get(cleaned)


def iter_single_step_rewrites(node: Node, rw_fn: RewriteFn, path: str = "root"):
    """Yield (transformed_full_tree, position_path) for every single-subtree application of rw_fn."""
    for candidate in rw_fn(node):
        yield candidate, path

    children = _get_children(node)
    if len(children) == 1:
        for sub_cand, sub_path in iter_single_step_rewrites(children[0], rw_fn, f"{path}.operand"):
            yield _rebuild_children(node, [sub_cand]), sub_path
    elif len(children) == 2:
        for sub_cand, sub_path in iter_single_step_rewrites(children[0], rw_fn, f"{path}.left"):
            yield _rebuild_children(node, [sub_cand, children[1]]), sub_path
        for sub_cand, sub_path in iter_single_step_rewrites(children[1], rw_fn, f"{path}.right"):
            yield _rebuild_children(node, [children[0], sub_cand]), sub_path


def identify_law(before: Node, after: Node) -> List[Dict[str, str]]:
    """
    Try every rewrite rule at every subtree position of `before` and return
    all laws that transform `before` into `after` in ONE rule application.
    """
    matches: List[Dict[str, str]] = []
    seen_laws = set()
    for law_name, rw_fn in RULE_REGISTRY:
        for cand, pos in iter_single_step_rewrites(before, rw_fn):
            if cand == after and law_name not in seen_laws:
                seen_laws.add(law_name)
                matches.append({"law": law_name, "position": pos})
                break
    return matches


def compare_cited_law(cited_law: Optional[str], detected_laws: List[str]) -> Dict[str, object]:
    """
    Compare a student's cited law against the engine-detected laws for that step.
    Returns {cited_raw, cited_normalized, detected_laws, mismatch, note}.
    """
    if not cited_law or not str(cited_law).strip() or str(cited_law).strip() in ("-", "none", "N/A"):
        return {
            "cited_raw": cited_law,
            "cited_normalized": None,
            "detected_laws": detected_laws,
            "mismatch": False,
            "note": "No law cited by student.",
        }

    norm = normalize_law_name(cited_law)
    if not detected_laws:
        return {
            "cited_raw": cited_law,
            "cited_normalized": norm or cited_law,
            "detected_laws": [],
            "mismatch": True,
            "note": f"Cited '{cited_law}', but no single rewrite law explains this transition.",
        }

    if norm and norm in detected_laws:
        return {
            "cited_raw": cited_law,
            "cited_normalized": norm,
            "detected_laws": detected_laws,
            "mismatch": False,
            "note": f"Cited law '{norm}' matches detected transformation.",
        }

    return {
        "cited_raw": cited_law,
        "cited_normalized": norm or cited_law,
        "detected_laws": detected_laws,
        "mismatch": True,
        "note": f"Law mismatch: student cited '{cited_law}', but step uses {', '.join(detected_laws)}.",
    }
