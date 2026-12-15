"""The book: a list of transactions and the questions we ask of it."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo


class UnbalancedError(ValueError):
    """The postings of a transaction do not sum to zero."""


@dataclass(frozen=True)
class Transaction:
    when: datetime  # timezone-aware, UTC
    memo: str
    postings: tuple[tuple[str, int], ...]


@dataclass
class Book:
    timezone: str = "America/New_York"
    transactions: list[Transaction] = field(default_factory=list)

    def add(self, transaction: Transaction) -> None:
        off_by = sum(cents for _, cents in transaction.postings)
        if off_by:
            raise UnbalancedError(f"{transaction.memo!r} is off by {off_by} cents")
        self.transactions.append(transaction)

    def trial_balance(self) -> int:
        """Zero when the books balance."""
        return sum(cents for t in self.transactions for _, cents in t.postings)

    def monthly(self, month: str) -> dict[str, int]:
        """Totals per account for a month written as '2026-06'."""
        totals: dict[str, int] = defaultdict(int)
        zone = ZoneInfo(self.timezone)
        for t in self.transactions:
            if t.when.astimezone(zone).strftime("%Y-%m") == month:
                for account, cents in t.postings:
                    totals[account] += cents
        return dict(totals)
