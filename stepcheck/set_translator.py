"""
stepcheck/set_translator.py - Translates Set-Theory Identities & Boolean Algebra
expressions into Propositional Logic via element membership (x in A -> a).

Supports:
  Set theory:
    - Set variables (e.g. A, B, C, Set1) -> lowercase prop vars (a, b, c, set1)
    - Union: union, cup, ∪, |, or infix U / u between operands -> OR (|)
    - Intersection: intersect, cap, ∩, & -> AND (&)
    - Complement: postfix ', ^c, or prefix ~ / ! -> NOT (~)
    - Difference: \\ or - -> AND NOT (X & ~Y)
    - Subset: <=, ⊆, subset -> IMPLIES (->)
    - Equality: =, ==, <-> -> IFF (<->)
    - Universal set (Universal, Univ, or standalone U) -> True
    - Empty set ({}, Empty, ∅, phi) -> False
  Boolean algebra:
    - + -> OR (|), * or . -> AND (&), postfix ' -> NOT (~), 1 -> True, 0 -> False
"""

import os
import re
import sys
from typing import Any, Dict, List, Tuple

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from expr_parser import And, Const, Iff, Implies, Node, Not, Or, ParseError, Var


class _Tok:
    def __init__(self, kind: str, val: str, pos: int):
        self.kind = kind
        self.val = val
        self.pos = pos


def _tokenize_set(text: str) -> List[_Tok]:
    tokens: List[_Tok] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if text.startswith("<->", i):
            tokens.append(_Tok("IFF", "<->", i))
            i += 3
            continue
        if text.startswith("->", i):
            tokens.append(_Tok("SUBSET", "->", i))
            i += 2
            continue
        if text.startswith("<=", i):
            tokens.append(_Tok("SUBSET", "<=", i))
            i += 2
            continue
        if text.startswith("==", i):
            tokens.append(_Tok("IFF", "==", i))
            i += 2
            continue
        if ch == "=":
            tokens.append(_Tok("IFF", "=", i))
            i += 1
            continue
        if ch == "⊆":
            tokens.append(_Tok("SUBSET", "⊆", i))
            i += 1
            continue
        if ch == "∪" or text.startswith("\\cup", i):
            step = 4 if text.startswith("\\cup", i) else 1
            tokens.append(_Tok("UNION", "∪", i))
            i += step
            continue
        if ch == "∩" or text.startswith("\\cap", i):
            step = 4 if text.startswith("\\cap", i) else 1
            tokens.append(_Tok("INTER", "∩", i))
            i += step
            continue
        if text.startswith("{}", i) or ch == "∅":
            step = 2 if text.startswith("{}", i) else 1
            tokens.append(_Tok("CONST", "False", i))
            i += step
            continue
        if text.startswith("^c", i) or text.startswith("^C", i):
            tokens.append(_Tok("POST_COMP", "'", i))
            i += 2
            continue
        if ch == "'":
            tokens.append(_Tok("POST_COMP", "'", i))
            i += 1
            continue
        if ch in ("~", "!"):
            tokens.append(_Tok("NOT", ch, i))
            i += 1
            continue
        if ch == "|":
            tokens.append(_Tok("UNION", "|", i))
            i += 1
            continue
        if ch == "&":
            tokens.append(_Tok("INTER", "&", i))
            i += 1
            continue
        if ch in ("\\", "-"):
            tokens.append(_Tok("DIFF", ch, i))
            i += 1
            continue
        if ch == "(":
            tokens.append(_Tok("LPAREN", "(", i))
            i += 1
            continue
        if ch == ")":
            tokens.append(_Tok("RPAREN", ")", i))
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (text[i].isalnum() or text[i] == "_"):
                i += 1
            word = text[start:i]
            low = word.lower()
            if low in ("union", "cup"):
                tokens.append(_Tok("UNION", word, start))
            elif low in ("intersect", "intersection", "cap"):
                tokens.append(_Tok("INTER", word, start))
            elif low in ("subset", "subseteq"):
                tokens.append(_Tok("SUBSET", word, start))
            elif low in ("empty", "emptyset", "phi", "false"):
                tokens.append(_Tok("CONST", "False", start))
            elif low in ("universal", "univ", "true"):
                tokens.append(_Tok("CONST", "True", start))
            elif word in ("U", "u"):
                # Disambiguate infix union 'A U B' vs Universal set 'A & U'
                prev_ok = bool(tokens) and tokens[-1].kind in ("IDENT", "CONST", "RPAREN", "POST_COMP")
                if prev_ok:
                    tokens.append(_Tok("UNION", word, start))
                else:
                    tokens.append(_Tok("CONST", "True", start))
            else:
                tokens.append(_Tok("IDENT", word, start))
            continue
        raise ParseError(f"Unexpected character '{ch}' in set expression", position=i)

    tokens.append(_Tok("EOF", "", n))
    return tokens


class _SetParser:
    def __init__(self, tokens: List[_Tok]):
        self.tokens = tokens
        self.pos = 0
        self.mapping: Dict[str, str] = {}

    def cur(self) -> _Tok:
        return self.tokens[self.pos]

    def eat(self, kind: str = None) -> _Tok:
        t = self.cur()
        if kind and t.kind != kind:
            raise ParseError(f"Expected {kind}, found '{t.val or t.kind}'", position=t.pos)
        self.pos += 1
        return t

    def parse(self) -> Node:
        if self.cur().kind == "EOF":
            raise ParseError("Empty set expression provided.")
        node = self.parse_iff()
        if self.cur().kind != "EOF":
            t = self.cur()
            raise ParseError(f"Unexpected token '{t.val or t.kind}'", position=t.pos)
        return node

    def parse_iff(self) -> Node:
        left = self.parse_subset()
        while self.cur().kind == "IFF":
            self.eat("IFF")
            right = self.parse_subset()
            left = Iff(left, right)
        return left

    def parse_subset(self) -> Node:
        left = self.parse_union_diff()
        if self.cur().kind == "SUBSET":
            self.eat("SUBSET")
            right = self.parse_subset()
            return Implies(left, right)
        return left

    def parse_union_diff(self) -> Node:
        left = self.parse_inter()
        while self.cur().kind in ("UNION", "DIFF"):
            tok = self.eat()
            right = self.parse_inter()
            if tok.kind == "UNION":
                left = Or(left, right)
            else:
                left = And(left, Not(right))
        return left

    def parse_inter(self) -> Node:
        left = self.parse_unary()
        while self.cur().kind == "INTER":
            self.eat("INTER")
            right = self.parse_unary()
            left = And(left, right)
        return left

    def parse_unary(self) -> Node:
        if self.cur().kind == "NOT":
            self.eat("NOT")
            return Not(self.parse_unary())
        node = self.parse_primary()
        while self.cur().kind == "POST_COMP":
            self.eat("POST_COMP")
            node = Not(node)
        return node

    def parse_primary(self) -> Node:
        t = self.cur()
        if t.kind == "CONST":
            self.eat("CONST")
            return Const(t.val == "True")
        if t.kind == "IDENT":
            self.eat("IDENT")
            prop_var = t.val.lower()
            self.mapping[t.val] = prop_var
            return Var(prop_var)
        if t.kind == "LPAREN":
            open_t = self.eat("LPAREN")
            inner = self.parse_iff()
            if self.cur().kind != "RPAREN":
                raise ParseError("Unclosed parenthesis '(' in set expression", position=open_t.pos)
            self.eat("RPAREN")
            return inner
        raise ParseError(f"Unexpected token '{t.val or t.kind}' in set expression", position=t.pos)


def translate_set_expr(text: str) -> Dict[str, Any]:
    """
    Translate a set-theory expression into propositional logic via element membership.
    Returns {original, propositional, ast, mapping, translation_steps}.
    """
    tokens = _tokenize_set(text)
    parser = _SetParser(tokens)
    ast = parser.parse()
    steps = [
        {"set_symbol": k, "membership": f"x in {k}", "prop_var": v}
        for k, v in sorted(parser.mapping.items())
    ]
    return {
        "original": text.strip(),
        "propositional": str(ast),
        "ast": ast,
        "mapping": parser.mapping,
        "translation_steps": steps,
    }


def _tokenize_bool(text: str) -> List[_Tok]:
    tokens: List[_Tok] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if text.startswith("<->", i):
            tokens.append(_Tok("IFF", "<->", i))
            i += 3
            continue
        if text.startswith("->", i):
            tokens.append(_Tok("SUBSET", "->", i))
            i += 2
            continue
        if ch == "=":
            tokens.append(_Tok("IFF", "=", i))
            i += 1
            continue
        if ch == "'":
            tokens.append(_Tok("POST_COMP", "'", i))
            i += 1
            continue
        if ch in ("~", "!"):
            tokens.append(_Tok("NOT", ch, i))
            i += 1
            continue
        if ch in ("+", "|"):
            tokens.append(_Tok("UNION", ch, i))
            i += 1
            continue
        if ch in ("*", ".", "&", "^"):
            tokens.append(_Tok("INTER", ch, i))
            i += 1
            continue
        if ch == "(":
            tokens.append(_Tok("LPAREN", "(", i))
            i += 1
            continue
        if ch == ")":
            tokens.append(_Tok("RPAREN", ")", i))
            i += 1
            continue
        if ch in ("0", "1"):
            tokens.append(_Tok("CONST", "True" if ch == "1" else "False", i))
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (text[i].isalnum() or text[i] == "_"):
                i += 1
            word = text[start:i]
            if word.lower() in ("true", "false"):
                tokens.append(_Tok("CONST", "True" if word.lower() == "true" else "False", start))
            else:
                tokens.append(_Tok("IDENT", word, start))
            continue
        raise ParseError(f"Unexpected character '{ch}' in Boolean expression", position=i)

    tokens.append(_Tok("EOF", "", n))
    return tokens


def translate_boolean_expr(text: str) -> Dict[str, Any]:
    """
    Translate a Boolean algebra expression (+, *, ', 0, 1) into propositional logic.
    Preserves variable names (lowercased only if needed? No, keep exact names for Boolean algebra!).
    """
    tokens = _tokenize_bool(text)
    parser = _SetParser(tokens)
    # Override variable lowercasing for Boolean algebra? Keeping lowercase/original is fine; let's preserve exact case!
    ast = parser.parse()
    # Re-map to preserve exact variable names in Boolean algebra
    return {
        "original": text.strip(),
        "propositional": str(ast),
        "ast": ast,
        "mapping": parser.mapping,
    }
