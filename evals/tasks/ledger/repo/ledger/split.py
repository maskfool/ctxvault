"""Divide one amount between several accounts."""
from decimal import Decimal

from .money import round_cents


def split(cents: int, weights: list[int]) -> list[int]:
    total = sum(weights)
    return [round_cents(Decimal(cents) * weight / total) for weight in weights]
