"""Divide one amount between several accounts."""


def split(cents: int, weights: list[int]) -> list[int]:
    sign = -1 if cents < 0 else 1
    total = sum(weights)
    shares = [abs(cents) * weight // total for weight in weights]
    for i in range(abs(cents) - sum(shares)):
        shares[i] += 1
    return [sign * share for share in shares]
