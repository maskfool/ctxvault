"""Source text -> tokens."""
import re
from typing import NamedTuple

TAG = re.compile(r"(\{\{.*?\}\}|\{%.*?%\})")


class Token(NamedTuple):
    kind: str  # "text", "output" or "block"
    value: str


def tokenize(source: str) -> list[Token]:
    tokens = []
    for piece in TAG.split(source):
        if piece.startswith("{{"):
            tokens.append(Token("output", piece[2:-2].strip()))
        elif piece.startswith("{%"):
            tokens.append(Token("block", piece[2:-2].strip()))
        elif piece:
            tokens.append(Token("text", piece))
    return tokens
