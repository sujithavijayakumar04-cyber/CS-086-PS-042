# Decision log

1. Python 3.12, for short and readable business rules.
2. Money uses Decimal, rounded half up to the paisa, to avoid float errors.
3. Pricing changes nothing and only returns a quote, so it is easy to test.
4. Vehicle classes are an IntEnum, so a higher detected class is a simple comparison.
5. A return at exactly 24 hours is discounted.
6. A balance equal to the fee is approved.
7. A lower detected class counts towards 3 mismatches but has no penalty.
8. The third mismatch is penalised; later ones use the detected class without penalty.
9. Night discount covers 22:00 up to, but not including, 06:00.
10. A blacklisted tag pays twice the single fare, with no discounts or penalty.
11. A tag marked LOW_BALANCE stays declined until a top-up takes it above the threshold.
12. The resident charge of Rs 340 is taken at the first crossing of each 30-day period.
13. A pass is bought from the tag balance, and is refused if the tag cannot afford it.
14. A reversal appears in the settlement of the day it is requested.
15. Reversal refunds money but does not restore pass journeys, returns or mismatch counts.
16. Cash payments cannot be reversed, as nothing was taken from the tag.
17. An invalid command is logged and the run continues; an unreadable line stops the load.
