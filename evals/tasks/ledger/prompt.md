The books in this repo do not balance, and the monthly report is wrong.

Make the code follow every rule in `docs/RULES.md`. What users have reported so far:

- Importing `19.99` sometimes lands one cent short.
- Refunds written as `(12.50)` crash the import.
- A purchase split across three accounts leaves the trial balance off by a cent.
- SEK purchases (converted through EUR) differ by a cent from the bank's own figure.
- A purchase made late on 30 June in New York shows up in July.
- Negative amounts print wrongly in the report.

`Book.add` must also refuse a transaction whose postings do not sum to zero, by raising
`ledger.books.UnbalancedError`, and must leave the book unchanged when it does.

Keep the existing function names and signatures. Standard library only.
Run the tests with `python3 -m unittest`.
