"""Parsing, rounding and printing of money."""
from decimal import ROUND_HALF_UP, Decimal


def parse_amount(text: str) -> int:
    """Turn '$1,234.50' into 123450 cents."""
    cleaned = text.strip().replace(",", "").replace("$", "")
    return int(float(cleaned) * 100)


def round_cents(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_amount(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"
