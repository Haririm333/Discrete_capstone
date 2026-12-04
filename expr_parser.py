"""
expr_parser.py - Propositional Logic Expression Parser and Abstract Syntax Tree (AST).

Provides:
- AST Node classes: Var, Not, And, Or, Implies, Iff
- Tokenizer supporting standard and alternative propositional logic operators
- Recursive-descent parser respecting operator precedence
- ParseError with human-friendly error messages
"""

from typing import List, Optional, Set, Tuple


class ParseError(Exception):
    """Custom exception raised when expression parsing fails."""
    def __init__(self, message: str, position: Optional[int] = None):
        super().__init__(message)
        self.message = message
        self.position = position

    def __str__(self) -> str:
        if self.position is not None:
            return f"Parse Error at column {self.position + 1}: {self.message}"
        return f"Parse Error: {self.message}"


# ==========================================
# AST Nodes
# ==========================================

class Node:
    """Base class for all Propositional Logic AST nodes."""

    def __eq__(self, other) -> bool:
        raise NotImplementedError

    def __hash__(self) -> int:
        raise NotImplementedError

    def __repr__(self) -> str:
        return self.__str__()

    def get_variables(self) -> Set[str]:
        """Collect all variable names in the subtree."""
        raise NotImplementedError


class Const(Node):
    """Boolean constant True (T) or False (F)."""

    def __init__(self, value: bool):
        self.value = bool(value)

    def __str__(self) -> str:
        return "T" if self.value else "F"

    def __eq__(self, other) -> bool:
        return isinstance(other, Const) and self.value == other.value

    def __hash__(self) -> int:
        return hash(("Const", self.value))

    def get_variables(self) -> Set[str]:
        return set()


class Var(Node):
    """Propositional variable (e.g., p, q, rain)."""

    def __init__(self, name: str):
        if not name or not isinstance(name, str):
            raise ValueError("Variable name must be a non-empty string.")
        self.name = name

    def __str__(self) -> str:
        return self.name

    def __eq__(self, other) -> bool:
        return isinstance(other, Var) and self.name == other.name

    def __hash__(self) -> int:
        return hash(("Var", self.name))

    def get_variables(self) -> Set[str]:
        return {self.name}


class Not(Node):
    """Logical NOT (~ or !)."""

    def __init__(self, operand: Node):
        self.operand = operand

    def __str__(self) -> str:
        if isinstance(self.operand, Var):
            return f"~{self.operand}"
        return f"~({self.operand})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Not) and self.operand == other.operand

    def __hash__(self) -> int:
        return hash(("Not", self.operand))

    def get_variables(self) -> Set[str]:
        return self.operand.get_variables()


class And(Node):
    """Logical AND (& or ^)."""

    def __init__(self, left: Node, right: Node):
        self.left = left
        self.right = right

    def __str__(self) -> str:
        def wrap(child: Node) -> str:
            if isinstance(child, (Or, Implies, Iff)):
                return f"({child})"
            return str(child)
        return f"{wrap(self.left)} & {wrap(self.right)}"

    def __eq__(self, other) -> bool:
        return isinstance(other, And) and self.left == other.left and self.right == other.right

    def __hash__(self) -> int:
        return hash(("And", self.left, self.right))

    def get_variables(self) -> Set[str]:
        return self.left.get_variables() | self.right.get_variables()


class Or(Node):
    """Logical OR (| or v)."""

    def __init__(self, left: Node, right: Node):
        self.left = left
        self.right = right

    def __str__(self) -> str:
        def wrap(child: Node) -> str:
            if isinstance(child, (Implies, Iff)):
                return f"({child})"
            return str(child)
        return f"{wrap(self.left)} | {wrap(self.right)}"

    def __eq__(self, other) -> bool:
        return isinstance(other, Or) and self.left == other.left and self.right == other.right

    def __hash__(self) -> int:
        return hash(("Or", self.left, self.right))

    def get_variables(self) -> Set[str]:
        return self.left.get_variables() | self.right.get_variables()


class Implies(Node):
    """Conditional / Implication (->)."""

    def __init__(self, left: Node, right: Node):
        self.left = left
        self.right = right

    def __str__(self) -> str:
        def wrap_left(child: Node) -> str:
            if isinstance(child, Iff):
                return f"({child})"
            return str(child)

        def wrap_right(child: Node) -> str:
            if isinstance(child, Iff):
                return f"({child})"
            return str(child)

        return f"{wrap_left(self.left)} -> {wrap_right(self.right)}"

    def __eq__(self, other) -> bool:
        return isinstance(other, Implies) and self.left == other.left and self.right == other.right

    def __hash__(self) -> int:
        return hash(("Implies", self.left, self.right))

    def get_variables(self) -> Set[str]:
        return self.left.get_variables() | self.right.get_variables()


class Iff(Node):
    """Biconditional (<->)."""

    def __init__(self, left: Node, right: Node):
        self.left = left
        self.right = right

    def __str__(self) -> str:
        return f"{self.left} <-> {self.right}"

    def __eq__(self, other) -> bool:
        return isinstance(other, Iff) and self.left == other.left and self.right == other.right

    def __hash__(self) -> int:
        return hash(("Iff", self.left, self.right))

    def get_variables(self) -> Set[str]:
        return self.left.get_variables() | self.right.get_variables()


# ==========================================
# Tokenizer
# ==========================================

class Token:
    """Represents a lexical token."""
    def __init__(self, type_: str, value: str, pos: int):
        self.type = type_
        self.value = value
        self.pos = pos

    def __repr__(self) -> str:
        return f"Token({self.type}, {repr(self.value)}, pos={self.pos})"


def tokenize(text: str) -> List[Token]:
    """
    Tokenize an input string into tokens.
    Respects:
      - NOT: ~ or !
      - AND: & or ^
      - OR: | or 'v' (only treated as OR when surrounded by spaces)
      - IMPLIES: ->
      - IFF: <->
      - PARENS: ( and )
      - Variables: [A-Za-z_][A-Za-z0-9_]*
    """
    tokens: List[Token] = []
    i = 0
    n = len(text)

    while i < n:
        ch = text[i]

        if ch.isspace():
            i += 1
            continue

        # Check biconditional <->
        if text.startswith("<->", i):
            tokens.append(Token("IFF", "<->", i))
            i += 3
            continue

        # Check conditional ->
        if text.startswith("->", i):
            tokens.append(Token("IMPLIES", "->", i))
            i += 2
            continue

        # Check single-character operators
        if ch in ("~", "!"):
            tokens.append(Token("NOT", ch, i))
            i += 1
            continue

        if ch in ("&", "^"):
            tokens.append(Token("AND", ch, i))
            i += 1
            continue

        if ch == "|":
            tokens.append(Token("OR", ch, i))
            i += 1
            continue

        if ch == "(":
            tokens.append(Token("LPAREN", "(", i))
            i += 1
            continue

        if ch == ")":
            tokens.append(Token("RPAREN", ")", i))
            i += 1
            continue

        # Check 'v' as OR operator: only when surrounded by spaces!
        # Specifically: char at i is 'v' or 'V' and preceding char in text is whitespace
        # and next char in text is whitespace.
        if (ch == "v" or ch == "V"):
            prev_is_space = (i > 0 and text[i - 1].isspace())
            next_is_space = (i + 1 < n and text[i + 1].isspace())
            if prev_is_space and next_is_space:
                tokens.append(Token("OR", "v", i))
                i += 1
                continue

        # Identifier / Variable name / Boolean constant
        if ch.isalpha() or ch == "_":
            start_pos = i
            while i < n and (text[i].isalnum() or text[i] == "_"):
                i += 1
            name = text[start_pos:i]
            if name in ("True", "true"):
                tokens.append(Token("CONST", "True", start_pos))
            elif name in ("False", "false"):
                tokens.append(Token("CONST", "False", start_pos))
            else:
                tokens.append(Token("VAR", name, start_pos))
            continue

        if ch in ("0", "1"):
            tokens.append(Token("CONST", "True" if ch == "1" else "False", i))
            i += 1
            continue

        # Unknown symbol
        raise ParseError(f"Unexpected character '{ch}'", position=i)

    tokens.append(Token("EOF", "", n))
    return tokens


# ==========================================
# Recursive-Descent Parser
# ==========================================
# Precedence (low to high):
# 1. IFF (<->)
# 2. IMPLIES (->) (right-associative)
# 3. OR (| or v)
# 4. AND (& or ^)
# 5. NOT (~ or !)
# 6. Primary (Var or parenthesized expression)

class Parser:
    """Recursive-descent parser for propositional logic expressions."""

    def __init__(self, tokens: List[Token], original_text: str = ""):
        self.tokens = tokens
        self.original_text = original_text
        self.pos = 0

    def current_token(self) -> Token:
        return self.tokens[self.pos]

    def consume(self, expected_type: Optional[str] = None) -> Token:
        tok = self.current_token()
        if expected_type is not None and tok.type != expected_type:
            raise ParseError(
                f"Expected '{expected_type}', found '{tok.value or tok.type}'",
                position=tok.pos
            )
        self.pos += 1
        return tok

    def parse(self) -> Node:
        """Parse complete expression."""
        if not self.tokens or self.tokens[0].type == "EOF":
            raise ParseError("Empty expression provided.")

        node = self.parse_iff()

        if self.current_token().type != "EOF":
            tok = self.current_token()
            raise ParseError(
                f"Unexpected token '{tok.value or tok.type}' after valid expression",
                position=tok.pos
            )
        return node

    def parse_iff(self) -> Node:
        left = self.parse_implies()
        while self.current_token().type == "IFF":
            self.consume("IFF")
            right = self.parse_implies()
            left = Iff(left, right)
        return left

    def parse_implies(self) -> Node:
        left = self.parse_or()
        if self.current_token().type == "IMPLIES":
            self.consume("IMPLIES")
            # Implication is right-associative: p -> q -> r == p -> (q -> r)
            right = self.parse_implies()
            return Implies(left, right)
        return left

    def parse_or(self) -> Node:
        left = self.parse_and()
        while self.current_token().type == "OR":
            self.consume("OR")
            right = self.parse_and()
            left = Or(left, right)
        return left

    def parse_and(self) -> Node:
        left = self.parse_not()
        while self.current_token().type == "AND":
            self.consume("AND")
            right = self.parse_not()
            left = And(left, right)
        return left

    def parse_not(self) -> Node:
        if self.current_token().type == "NOT":
            tok = self.consume("NOT")
            # Can have multiple chained NOTs: ~~p
            operand = self.parse_not()
            return Not(operand)
        return self.parse_primary()

    def parse_primary(self) -> Node:
        tok = self.current_token()

        if tok.type == "CONST":
            self.consume("CONST")
            return Const(tok.value == "True")

        if tok.type == "VAR":
            self.consume("VAR")
            return Var(tok.value)

        if tok.type == "LPAREN":
            open_tok = self.consume("LPAREN")
            expr = self.parse_iff()
            if self.current_token().type != "RPAREN":
                raise ParseError("Unclosed parenthesis '('", position=open_tok.pos)
            self.consume("RPAREN")
            return expr

        if tok.type == "RPAREN":
            raise ParseError("Unmatched closing parenthesis ')'", position=tok.pos)

        if tok.type == "EOF":
            raise ParseError("Unexpected end of expression", position=tok.pos)

        raise ParseError(f"Unexpected token '{tok.value}'", position=tok.pos)


def parse(text: str) -> Node:
    """
    Parse a propositional logic expression string into an AST Node.

    Raises:
        ParseError: If syntax is invalid, parentheses are unbalanced, etc.
    """
    if not text or not text.strip():
        raise ParseError("Empty expression provided.")
    tokens = tokenize(text)
    parser = Parser(tokens, original_text=text)
    return parser.parse()
