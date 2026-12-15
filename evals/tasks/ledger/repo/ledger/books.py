"""The book: a list of transactions and the questions we ask of it."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime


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
        self.transactions.append(transaction)

    def trial_balance(self) -> int:
        """Zero when the books balance."""
        return sum(cents for t in self.transactions for _, cents in t.postings)

    def monthly(self, month: str) -> dict[str, int]:
        """Totals per account for a month written as '2026-06'."""
        totals: dict[str, int] = defaultdict(int)
        for t in self.transactions:
            if t.when.strftime("%Y-%m") == month:
                for account, cents in t.postings:
                    totals[account] += cents
        return dict(totals)
