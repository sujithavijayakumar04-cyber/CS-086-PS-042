# CS-086-PS-042: FASTag Toll and Violation Engine

Command-file driven toll-plaza back-end. Python 3.12, no UI.
Author: Sujitha V (2461031), Section 6BTIT.

## Run

    py -m fastag.engine data/sample.txt

It prints a decision log, then the daily settlement for each issuer bank.
On macOS or Linux use `python3` in place of `py`.

## Test

    py -m pip install pytest
    py -m pytest

## Command file format

One command per line, in time order. Lines starting with `#` are ignored.

| Command | Fields |
|---|---|
| PLAZA | id lanes=N nearest_km=N |
| TARIFF | plaza class fare |
| TAG | id class issuer balance status [resident=plaza:km] |
| TXN | id tag plaza lane detected_class time queue=seconds flag=Y/N |
| TOPUP | tag amount time |
| PASS | tag plaza time |
| REVERSE | txn time |

Classes: CAR, LCV, BUS_TRUCK, 3_AXLE, 4-6_AXLE, OVERSIZE.
Time format: 2027-01-01T10:00:00.

## Decision precedence

Hotlist, blacklist, queue waiver, monthly pass, resident, return journey,
night discount. The mismatch penalty is added after discounts.

## Modules

| File | Purpose |
|---|---|
| fastag/models.py | Data classes and enums |
| fastag/loader.py | Reads and validates the command file |
| fastag/pricing.py | Fare, discount and penalty |
| fastag/accounts.py | Payment, low balance and top-up |
| fastag/settlement.py | Fees, daily totals and reversal |
| fastag/engine.py | Keeps state and writes the logs |

## Documents

- Design: design.pdf
- Decision log: DECISIONS.md
- Demo video: (link to be added)

## Limitations

- `data/sample.txt` is made-up data; official sample files have not been received.
- Stretch goals (closed tolling, GPS tolling) are not implemented.
- Data is kept in memory for one run.
