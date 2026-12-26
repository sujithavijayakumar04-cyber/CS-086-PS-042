from decimal import Decimal

import pytest

from fastag.loader import CommandError, load, parse_line
from fastag.models import VehicleClass


def test_sample_file_loads():
    assert len(load("data/sample.txt")) == 15


def test_resident_tag():
    _, tag = parse_line("TAG T9 CAR HDFC 10.50 ACTIVE resident=P1:20")
    assert tag.balance == Decimal("10.50")
    assert tag.resident_km == 20


def test_axle_names():
    _, row = parse_line("TARIFF P1 4-6_AXLE 445")
    assert row[1] is VehicleClass.AXLE_4_6


@pytest.mark.parametrize("line", [
    "TAG T9 BIKE HDFC 10 ACTIVE",
    "TAG T9 CAR HDFC -5 ACTIVE",
    "TOPUP T9 abc 2027-01-01T00:00:00",
    "TXN X1 T1 P1 L1 CAR 2027-01-01T00:00:00",
    "FLY T9",
])
def test_bad_lines_are_rejected(line):
    with pytest.raises(CommandError):
        parse_line(line)
