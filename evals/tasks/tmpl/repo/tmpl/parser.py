"""Tokens -> a tree of nodes."""
from dataclasses import dataclass

from .errors import TemplateError
from .lexer import Token


@dataclass
class Text:
    value: str


@dataclass
class Output:
    path: str
    filters: list[str]


@dataclass
class If:
    path: str
    body: list


@dataclass
class For:
    name: str
    path: str
    body: list


def parse(tokens: list[Token]) -> list:
    nodes, rest = _parse_until(tokens, None)
    return nodes


def _parse_until(tokens: list[Token], end: str | None) -> tuple[list, list[Token]]:
    nodes = []
    while tokens:
        token, tokens = tokens[0], tokens[1:]
        if token.kind == "text":
            nodes.append(Text(token.value))
        elif token.kind == "output":
            path, *filters = token.value.split("|")
            nodes.append(Output(path.strip(), [f.strip() for f in filters]))
        elif token.value == end:
            return nodes, tokens
        else:
            words = token.value.split()
            if words[0] == "if":
                body, tokens = _parse_until(tokens, "endif")
                nodes.append(If(words[1], body))
            elif words[0] == "for":
                body, tokens = _parse_until(tokens, "endfor")
                nodes.append(For(words[1], words[3], body))
            else:
                raise TemplateError(f"unknown tag {words[0]}")
    return nodes, tokens
