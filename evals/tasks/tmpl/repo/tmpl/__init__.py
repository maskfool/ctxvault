"""A small template engine. See docs/SYNTAX.md."""
from .errors import TemplateError
from .lexer import tokenize
from .parser import parse
from .renderer import render_nodes

__all__ = ["TemplateError", "render"]


def render(source: str, context: dict) -> str:
    return render_nodes(parse(tokenize(source)), context)
