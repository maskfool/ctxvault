"""The monthly report."""
from .books import Book
from .money import format_amount


def render(book: Book, month: str) -> str:
    lines = [f"Report for {month}"]
    for account, cents in sorted(book.monthly(month).items()):
        lines.append(f"{account:<12}{format_amount(cents):>12}")
    return "\n".join(lines)
