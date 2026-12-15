"""Currency conversion. Rates are strings so they stay exact."""
from decimal import Decimal

from .money import round_cents

# How to get from a currency to USD: one rate, or a chain of rates applied in order.
RATES: dict[str, tuple[str, ...]] = {
    "USD": ("1",),
    "EUR": ("1.0835",),
    "GBP": ("1.2650",),
    "SEK": ("0.0871", "1.0835"),
}


def to_usd(cents: int, currency: str) -> int:
    value = Decimal(cents)
    for rate in RATES[currency]:
        value *= Decimal(rate)
    return round_cents(value)
