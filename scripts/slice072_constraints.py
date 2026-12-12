"""Compare the two reviewed attribution CHECK expressions with PostgreSQL deparse output."""

import re

TOKEN = re.compile(r"\s+|'(?:[^']|'')*'|::|<>|[=~(),\[\]]|[a-zA-Z_][a-zA-Z_0-9]*")
PRECEDENCE = {"or": 1, "and": 2, "=": 3, "<>": 3, "~": 3, "is": 3, "in": 3}
NAMES = {"audit_actor_identifier_check", "audit_actor_model_check"}


class Predicate:
    """Small grammar for the reviewed expressions. Reject every unrecognized token."""

    def __init__(self, value):
        self.tokens = []
        end = 0
        for match in TOKEN.finditer(value):
            if match.start() != end:
                raise ValueError("unrecognized-attribution-expression-token")
            token = match[0]
            if not token.isspace():
                self.tokens.append(token if token.startswith("'") else token.lower())
            end = match.end()
        if end != len(value):
            raise ValueError("unrecognized-attribution-expression-token")
        self.index = 0

    def peek(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else ""

    def take(self, expected=None):
        token = self.peek()
        if not token or (expected is not None and token != expected):
            raise ValueError("unexpected-attribution-expression-token")
        self.index += 1
        return token

    def parse(self):
        tree = self.expression()
        if self.peek():
            raise ValueError("trailing-attribution-expression-token")
        return tree

    def expression(self, minimum=1):
        token = self.take()
        if token == "(":
            left = self.expression()
            self.take(")")
        elif token == "array":
            left = ("array", self.items("[", "]"))
        elif token.startswith("'"):
            left = ("literal", token)
        elif token.isidentifier():
            left = ("identifier", token)
        else:
            raise ValueError("unsupported-attribution-expression-operand")
        # PostgreSQL may show implicit relabels from unmodified varchar to text.
        while self.peek() == "::":
            self.take()
            target = self.take()
            if target == "character":
                self.take("varying")
            elif target not in {"varchar", "text"}:
                raise ValueError("unsupported-attribution-expression-cast")
            if left[0] == "array":
                self.take("[")
                self.take("]")
            elif left[0] not in {"identifier", "literal"}:
                raise ValueError("unsupported-attribution-expression-cast")
        while (precedence := PRECEDENCE.get(self.peek(), 0)) >= minimum:
            op = self.take()
            if op == "is":
                negated = self.peek() == "not"
                if negated:
                    self.take()
                self.take("null")
                left = ("is-not-null" if negated else "is-null", left)
            elif op == "in":
                left = ("in", left, self.items("(", ")"))
            elif op == "=" and self.peek() == "any":
                self.take()
                self.take("(")
                array = self.expression()
                self.take(")")
                if array[0] != "array":
                    raise ValueError("unsupported-attribution-expression-array")
                left = ("in", left, array[1])
            else:
                right = self.expression(precedence + 1)
                if op in {"or", "and"}:
                    first = left[1:] if left[0] == op else (left,)
                    second = right[1:] if right[0] == op else (right,)
                    left = (op, *first, *second)
                else:
                    left = (op, left, right)
        return left

    def items(self, opening, closing):
        self.take(opening)
        values = [self.expression()]
        while self.peek() == ",":
            self.take()
            values.append(self.expression())
        self.take(closing)
        if any(value[0] != "literal" for value in values):
            raise ValueError("unsupported-attribution-expression-list")
        return tuple(values)


def verify_constraints(rows, source):
    declarations = re.findall(
        r"ALTER TABLE audit\.events ADD CONSTRAINT (\w+) CHECK (.*?);", source, re.S
    )
    if len(declarations) != 2 or {name for name, _ in declarations} != NAMES:
        raise ValueError("unexpected-reviewed-attribution-constraint-set")
    expected = {name: Predicate(expression).parse() for name, expression in declarations}
    if len(rows) != len(expected) or {row[0] for row in rows} != NAMES:
        raise ValueError("unexpected-live-attribution-constraint-set")
    for name, kind, validated, local, no_inherit, parent, inherit_count, expression in rows:
        if (
            (kind, validated, local, no_inherit, parent, inherit_count)
            != ("c", True, True, False, 0, 0)
            or type(expression) is not str
            or Predicate(expression).parse() != expected[name]
        ):
            raise ValueError("unexpected-attribution-constraint-definition")
