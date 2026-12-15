"""Tokens -> a tree of nodes."""
import re
from dataclasses import dataclass, field

from .errors import TemplateError
from .filters import FILTERS, TAKES_ARGUMENT
from .lexer import Token

PATH = r"[A-Za-z_][\w.]*"
FILTER = re.compile(r'\s*\|\s*(\w+)\s*(?::\s*("[^"]*"|-?\d+))?\s*')


@dataclass
class Text:
    value: str


@dataclass
class Output:
    path: str
    filters: list[tuple]  # (name, *argument)


@dataclass
class If:
    branches: list[tuple]  # (negated, path, body)
    otherwise: list = field(default_factory=list)


@dataclass
class For:
    name: str
    path: str
    body: list
    otherwise: list = field(default_factory=list)


def fail(token: Token, message: str):
    raise TemplateError(f"line {token.line}: {message}")


def parse(tokens: list[Token]) -> list:
    return Parser(tokens).body(None, ())[0]


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = iter(tokens)

    def body(self, opener: Token | None, stops: tuple[str, ...]) -> tuple[list, Token | None]:
        """Parse until a tag named in `stops`, and return that tag as well."""
        nodes = []
        for token in self.tokens:
            if token.kind == "text":
                nodes.append(Text(token.value))
                continue
            if token.kind == "output":
                nodes.append(parse_output(token))
                continue
            word = token.value.split(None, 1)[0] if token.value else ""
            if word in stops:
                return nodes, token
            if word == "if":
                nodes.append(self.parse_if(token))
            elif word == "for":
                nodes.append(self.parse_for(token))
            else:
                fail(token, f"unexpected tag {token.value!r}")
        if opener is not None:
            fail(opener, f"{opener.value!r} is never closed")
        return nodes, None

    def parse_if(self, opener: Token) -> If:
        node, token = If([]), opener
        while True:
            match = re.fullmatch(rf"(?:if|elif)\s+(not\s+)?({PATH})", token.value)
            if not match:
                fail(token, f"bad condition {token.value!r}")
            body, end = self.body(opener, ("elif", "else", "endif"))
            node.branches.append((bool(match[1]), match[2], body))
            if not end.value.startswith("elif"):
                break
            token = end
        node.otherwise = self.finish(opener, end, "endif")
        return node

    def parse_for(self, opener: Token) -> For:
        match = re.fullmatch(rf"for\s+([A-Za-z_]\w*)\s+in\s+({PATH})", opener.value)
        if not match:
            fail(opener, f"bad loop {opener.value!r}")
        body, end = self.body(opener, ("else", "endfor"))
        return For(match[1], match[2], body, self.finish(opener, end, "endfor"))

    def finish(self, opener: Token, end: Token, closer: str) -> list:
        """Parse the `else` part, if `end` starts one, up to the closing tag."""
        otherwise = []
        if end.value == "else":
            otherwise, end = self.body(opener, (closer,))
        if end.value != closer:
            fail(end, f"expected {closer}, found {end.value!r}")
        return otherwise


def parse_output(token: Token) -> Output:
    path = re.match(PATH, token.value)
    if not path:
        fail(token, f"bad output {token.value!r}")
    filters, position = [], path.end()
    while position < len(token.value):
        match = FILTER.match(token.value, position)
        if not match:
            fail(token, f"bad filter in {token.value!r}")
        name, raw = match.groups()
        if name not in FILTERS:
            fail(token, f"unknown filter {name!r}")
        if (raw is not None) != (name in TAKES_ARGUMENT):
            fail(token, f"filter {name!r} {'needs an' if raw is None else 'takes no'} argument")
        argument = () if raw is None else (raw[1:-1] if raw.startswith('"') else int(raw),)
        filters.append((name, *argument))
        position = match.end()
    return Output(path[0], filters)
