"""A tree of nodes -> text."""
from .filters import FILTERS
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
            value = lookup(node.path, context)
            for name in node.filters:
                value = FILTERS[name](value)
            out.append("" if value is None else str(value))
        elif isinstance(node, If):
            if lookup(node.path, context):
                out.append(render_nodes(node.body, context))
        elif isinstance(node, For):
            for item in lookup(node.path, context) or []:
                context[node.name] = item
                out.append(render_nodes(node.body, context))
    return "".join(out)
