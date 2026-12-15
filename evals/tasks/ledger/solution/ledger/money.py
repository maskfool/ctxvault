"""Parsing, rounding and printing of money."""
from decimal import ROUND_HALF_EVEN, Decimal


def parse_amount(text: str) -> int:
    """Turn '$1,234.50' into 123450 cents, and '(12.50)' into -1250."""
    cleaned = text.strip().replace(",", "").replace("$", "")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    return round_cents(Decimal(cleaned) * 100)


def round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def format_amount(cents: int) -> str:
    whole, part = divmod(abs(cents), 100)
    return f"{'-' if cents < 0 else ''}{whole}.{part:02d}"
