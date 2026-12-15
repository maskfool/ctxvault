"""Read the bank's CSV export into a book.

Columns: when (UTC, ISO 8601), memo, amount, currency, source, accounts.
`accounts` lists targets with weights, e.g. `groceries:2;household:1`.
"""
import csv
import io
from datetime import datetime

from .books import Book, Transaction
from .fx import to_usd
from .money import parse_amount
from .split import split


def parse_accounts(text: str) -> tuple[list[str], list[int]]:
    names, weights = [], []
    for part in text.split(";"):
        name, _, weight = part.partition(":")
        names.append(name.strip())
        weights.append(int(weight or 1))
    return names, weights


def import_csv(book: Book, text: str) -> int:
    """Add every row to the book and return how many were added."""
    count = 0
    for row in csv.DictReader(io.StringIO(text)):
        usd = to_usd(parse_amount(row["amount"]), row["currency"])
        names, weights = parse_accounts(row["accounts"])
        postings = list(zip(names, split(usd, weights)))
        postings.append((row["source"], -usd))
        when = datetime.fromisoformat(row["when"].replace("Z", "+00:00"))
        book.add(Transaction(when, row["memo"], tuple(postings)))
        count += 1
    return count
