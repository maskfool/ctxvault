"""Source text -> tokens."""
import re
from typing import NamedTuple

from .errors import TemplateError

OPEN = re.compile(r"\{\{|\{%|\{#")
# The inside of a tag: quoted strings are skipped whole, so they may contain the closer.
CLOSE = {
    "{{": re.compile(r'((?:"[^"]*"|[^"])*?)\}\}', re.S),
    "{%": re.compile(r'((?:"[^"]*"|[^"])*?)%\}', re.S),
    "{#": re.compile(r"(.*?)#\}", re.S),
}
KIND = {"{{": "output", "{%": "block"}


class Token(NamedTuple):
    kind: str  # "text", "output" or "block"
    value: str
    line: int


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    position, strip_next = 0, False

    def add_text(text: str, strip_end: bool, at: int) -> None:
        if strip_next:
            text = text.lstrip()
        if strip_end:
            text = text.rstrip()
        if text:
            tokens.append(Token("text", text, source.count("\n", 0, at) + 1))

    while opening := OPEN.search(source, position):
        start = opening.start()
        line = source.count("\n", 0, start) + 1
        closing = CLOSE[opening[0]].match(source, opening.end())
        if closing is None:
            raise TemplateError(f"line {line}: {opening[0]} is never closed")
        inside = closing[1]
        is_comment = opening[0] == "{#"
        add_text(source[position:start], not is_comment and inside.startswith("-"), position)
        position, strip_next = closing.end(), False
        if not is_comment:
            strip_next = inside.endswith("-")
            tokens.append(Token(KIND[opening[0]], inside.removeprefix("-").removesuffix("-").strip(), line))
    add_text(source[position:], False, position)
    return tokens
