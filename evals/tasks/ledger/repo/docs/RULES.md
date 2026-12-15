# Bookkeeping rules

1. Money is a whole number of cents, held in an `int`. It never passes through a `float`.
2. When a calculation needs rounding, round half to even, and round **once**, at the end.
   A conversion through a middle currency is one calculation.
3. Banks write a negative amount as `-12.50` or as `(12.50)`. Both may carry `$` and `,`.
4. A split must add up to the amount being split. Each share is first rounded toward zero;
   the cents left over then go one each to the accounts in the order they are listed. A
   negative amount splits as the mirror image of the positive one.
5. An entry belongs to the month of its **local** date in the book's timezone. Timestamps
   in the import file are UTC.
6. The postings of a transaction sum to zero.
7. Amounts print as `1234.50` and `-1.50`.
