from datetime import datetime, timedelta
from decimal import Decimal as D

import pytest

from fastag.settlement import Settlement

START = datetime(2027, 1, 1, 10, 0)


def paid():
    book = Settlement()
    book.record("X1", START, "HDFC", D("85.00"), "TAG")
    return book


def test_fees():
    row = paid().daily(START.date())["HDFC"]
    assert (row["bank_fee"], row["switch_fee"], row["concessionaire"]) == (
        D("0.85"), D("0.21"), D("83.94"))


def test_cash_goes_fully_to_concessionaire():
    book = Settlement()
    book.record("X2", START, "SBI", D("170"), "CASH")
    assert book.daily(START.date())["SBI"]["concessionaire"] == D("170")


def test_reversal_at_exactly_48_hours():
    book = paid()
    later = START + timedelta(hours=48)
    assert book.reverse("X1", later) == D("85.00")
    assert book.daily(later.date())["HDFC"]["concessionaire"] == D("-83.94")


def test_late_reversal_is_a_dispute():
    book = paid()
    assert book.reverse("X1", START + timedelta(hours=48, seconds=1)) == 0
    assert book.disputes == ["X1"]


def test_cannot_reverse_twice():
    book = paid()
    book.reverse("X1", START)
    with pytest.raises(ValueError):
        book.reverse("X1", START)
