import unittest
from datetime import datetime, timezone
from decimal import Decimal

from ledger import books
from ledger.books import Book, Transaction
from ledger.fx import to_usd
from ledger.importer import import_csv
from ledger.money import format_amount, parse_amount, round_cents
from ledger.report import render
from ledger.split import split

HEADER = "when,memo,amount,currency,source,accounts\n"


class Hidden(unittest.TestCase):
    def test_parse_is_exact(self):
        for whole in range(0, 200):
            for cents in (1, 15, 29, 57, 99):
                self.assertEqual(parse_amount(f"{whole}.{cents:02d}"), whole * 100 + cents)

    def test_parse_negatives(self):
        self.assertEqual(parse_amount("(12.50)"), -1250)
        self.assertEqual(parse_amount("($1,234.50)"), -123450)
        self.assertEqual(parse_amount("-12.50"), -1250)

    def test_round_half_even(self):
        self.assertEqual([round_cents(Decimal(x)) for x in ("0.5", "1.5", "2.5", "-2.5")], [0, 2, 2, -2])

    def test_chain_rounds_once(self):
        for cents in range(1, 3000, 7):
            want = round_cents(Decimal(cents) * Decimal("0.0871") * Decimal("1.0835"))
            self.assertEqual(to_usd(cents, "SEK"), want)

    def test_split_adds_up(self):
        for cents in range(-200, 201):
            self.assertEqual(sum(split(cents, [1, 1, 1])), cents)
            self.assertEqual(sum(split(cents, [2, 1, 4])), cents)

    def test_split_leftovers_go_in_order(self):
        self.assertEqual(split(100, [1, 1, 1]), [34, 33, 33])
        self.assertEqual(split(101, [1, 1, 1]), [34, 34, 33])

    def test_split_negative_mirrors(self):
        self.assertEqual(split(-101, [1, 1, 1]), [-34, -34, -33])

    def test_month_is_local(self):
        book = Book()
        import_csv(book, HEADER + "2026-07-01T02:30:00Z,Late dinner,40.00,USD,checking,food\n")
        self.assertEqual(book.monthly("2026-06"), {"food": 4000, "checking": -4000})
        self.assertEqual(book.monthly("2026-07"), {})

    def test_month_follows_the_books_timezone(self):
        book = Book(timezone="Asia/Kolkata")
        import_csv(book, HEADER + "2026-06-30T19:00:00Z,Tea,1.00,USD,checking,food\n")
        self.assertEqual(book.monthly("2026-07"), {"food": 100, "checking": -100})

    def test_unbalanced_is_refused(self):
        book = Book()
        bad = Transaction(datetime(2026, 6, 1, tzinfo=timezone.utc), "bad", (("a", 100), ("b", -99)))
        with self.assertRaises(books.UnbalancedError):
            book.add(bad)
        self.assertEqual(book.transactions, [])

    def test_format_negative(self):
        self.assertEqual([format_amount(c) for c in (123450, -150, -5, 0)], ["1234.50", "-1.50", "-0.05", "0.00"])

    def test_refund_end_to_end(self):
        book = Book()
        import_csv(book, HEADER + "2026-06-10T15:00:00Z,Refund,(10.00),EUR,checking,a:1;b:1;c:1\n")
        self.assertEqual(book.trial_balance(), 0)
        self.assertEqual(book.monthly("2026-06"), {"a": -362, "b": -361, "c": -361, "checking": 1084})
        self.assertIn("-3.62", render(book, "2026-06"))
