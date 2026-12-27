from decimal import Decimal as D

import pytest

from fastag.accounts import collect, top_up
from fastag.models import Tag, TagStatus, VehicleClass
from fastag.pricing import Quote


def car(balance, status=TagStatus.ACTIVE):
    return Tag("T1", VehicleClass.CAR, "HDFC", D(balance), status)


def test_balance_equal_to_fee_is_approved():
    tag = car("85")
    assert collect(tag, Quote(fare=D("85"))) == ("APPROVED", "TAG", D("85"))
    assert tag.balance == 0


def test_low_balance_pays_double_cash():
    tag = car("84.99")
    assert collect(tag, Quote(fare=D("85"))) == ("DECLINED", "CASH", D("170"))
    assert tag.status is TagStatus.LOW_BALANCE and tag.balance == D("84.99")


def test_top_up_must_go_above_threshold():
    tag = car("100", TagStatus.LOW_BALANCE)
    top_up(tag, D("100"))
    assert tag.status is TagStatus.LOW_BALANCE
    top_up(tag, D("100"))
    assert tag.status is TagStatus.ACTIVE


def test_small_top_up_is_rejected():
    with pytest.raises(ValueError):
        top_up(car("0"), D("99"))
