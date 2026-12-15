import unittest

from ledger.books import Book
from ledger.importer import import_csv
from ledger.report import render

HEADER = "when,memo,amount,currency,source,accounts\n"


class LedgerTest(unittest.TestCase):
    def test_simple_import_balances(self):
        book = Book()
        added = import_csv(book, HEADER + "2026-06-10T15:00:00Z,Lunch,12.50,USD,checking,food\n")
        self.assertEqual(added, 1)
        self.assertEqual(book.trial_balance(), 0)
        self.assertEqual(book.monthly("2026-06"), {"food": 1250, "checking": -1250})

    def test_report_lists_accounts(self):
        book = Book()
        import_csv(book, HEADER + "2026-06-10T15:00:00Z,Lunch,12.00,USD,checking,food\n")
        self.assertIn("food", render(book, "2026-06"))


if __name__ == "__main__":
    unittest.main()
