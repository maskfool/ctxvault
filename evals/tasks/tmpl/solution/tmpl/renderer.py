"""A tree of nodes -> text."""
from html import escape

from .filters import FILTERS, Safe
from .parser import For, If, Output, Text


def lookup(path: str, context: dict):
    value = context
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        else:
            value = getattr(value, part, None)
    return value


def render_nodes(nodes: list, context: dict) -> str:
    out = []
    for node in nodes:
        if isinstance(node, Text):
            out.append(node.value)
        elif isinstance(node, Output):
            out.append(render_output(node, context))
        elif isinstance(node, If):
            out.append(render_nodes(choose_branch(node, context), context))
        elif isinstance(node, For):
            out.append(render_loop(node, context))
    return "".join(out)


def render_output(node: Output, context: dict) -> str:
    value = lookup(node.path, context)
    for name, *argument in node.filters:
        value = FILTERS[name](value, *argument)
    if value is None:
        return ""
    return str(value) if isinstance(value, Safe) else escape(str(value))


def choose_branch(node: If, context: dict) -> list:
    for negated, path, body in node.branches:
        if bool(lookup(path, context)) != negated:
            return body
    return node.otherwise


def render_loop(node: For, context: dict) -> str:
    items = list(lookup(node.path, context) or [])
    if not items:
        return render_nodes(node.otherwise, context)
    out = []
    for index, item in enumerate(items, start=1):
        loop = {"index": index, "first": index == 1, "last": index == len(items)}
        out.append(render_nodes(node.body, {**context, node.name: item, "loop": loop}))
    return "".join(out)
