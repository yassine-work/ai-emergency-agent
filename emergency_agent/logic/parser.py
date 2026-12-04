"""Tiny recursive-descent parser for atoms and Horn rules.

Grammar::

    rule   := body ("->" | "→") atom
    body   := atom (("&" | "∧" | "AND") atom)*
    atom   := NAME "(" [term ("," term)*] ")"
    term   := NUMBER | NAME | NAME "(" term ("," term)* ")"

Lowercase-initial names are variables, others are constants.
"""

from __future__ import annotations

import re

from .terms import Atom, Const, Fn, Term, Var, const

_TOKEN = re.compile(r"\s*(->|→|∧|&|\(|\)|,|-?\d+\.\d+|-?\d+|[A-Za-z_][A-Za-z0-9_]*)")


def _tokenize(text: str) -> list[str]:
    tokens, pos = [], 0
    text = text.strip()
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise SyntaxError(f"unexpected character at {pos}: {text[pos:pos + 10]!r}")
        tokens.append(m.group(1))
        pos = m.end()
    return [("&" if t in ("∧", "AND") else "->" if t == "→" else t) for t in tokens]


class _Parser:
    def __init__(self, text: str) -> None:
        self.tokens = _tokenize(text)
        self.i = 0

    def peek(self) -> str | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self, expected: str | None = None) -> str:
        tok = self.peek()
        if tok is None or (expected is not None and tok != expected):
            raise SyntaxError(f"expected {expected or 'token'}, got {tok!r}")
        self.i += 1
        return tok

    def term(self) -> Term:
        tok = self.take()
        if re.fullmatch(r"-?\d+", tok):
            return Const(int(tok))
        if re.fullmatch(r"-?\d+\.\d+", tok):
            return const(float(tok))
        if self.peek() == "(":
            return Fn(tok, self.arglist())
        return Var(tok) if tok[0].islower() else Const(tok)

    def arglist(self) -> tuple[Term, ...]:
        self.take("(")
        args: list[Term] = []
        if self.peek() != ")":
            args.append(self.term())
            while self.peek() == ",":
                self.take(",")
                args.append(self.term())
        self.take(")")
        return tuple(args)

    def atom(self) -> Atom:
        name = self.take()
        if not name[0].isupper():
            raise SyntaxError(f"predicate names start with an uppercase letter: {name!r}")
        return Atom(name, self.arglist())

    def done(self) -> None:
        if self.peek() is not None:
            raise SyntaxError(f"trailing tokens: {self.tokens[self.i:]}")


def parse_atom(text: str) -> Atom:
    """Parse ``"HasSymptom(x, ChestPain)"``."""
    p = _Parser(text)
    a = p.atom()
    p.done()
    return a


def parse_rule(text: str) -> tuple[list[Atom], Atom]:
    """Parse ``"A(x) & B(x) -> C(x)"`` into ``(body, head)``."""
    p = _Parser(text)
    body = [p.atom()]
    while p.peek() == "&":
        p.take("&")
        body.append(p.atom())
    p.take("->")
    head = p.atom()
    p.done()
    return body, head
