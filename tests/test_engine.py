from decimal import Decimal as D

from fastag.engine import Engine
from fastag.loader import parse_line

SETUP = ["PLAZA P1 lanes=4 nearest_km=60", "TARIFF P1 CAR 85", "TARIFF P1 LCV 140"]


def run(*lines):
    engine = Engine()
    engine.run([parse_line(line) for line in SETUP + list(lines)])
    return engine


def txn(number, hour, cls="CAR", day=1, tag="T1"):
    return (f"TXN X{number} {tag} P1 L1 {cls} 2027-01-{day:02d}T{hour:02d}:00:00 "
            "queue=0 flag=N")


def car(balance=1000, extra=""):
    return f"TAG T1 CAR HDFC {balance} ACTIVE {extra}"


def test_only_one_return_in_24_hours():
    engine = run(car(), txn(1, 8), txn(2, 10), txn(3, 12), txn(4, 14))
    assert engine.tags["T1"].balance == D("1000") - D("85") * 3 - D("42.50")


def test_pass_purchase_then_free_journey():
    engine = run(car(3000), "PASS T1 P1 2027-01-01T07:00:00", txn(1, 8))
    assert engine.tags["T1"].balance == D("166.67")


def test_resident_pays_once_a_month():
    engine = run(car(1000, "resident=P1:10"), txn(1, 8), txn(2, 10))
    assert engine.tags["T1"].balance == D("660.00")


def test_fourth_mismatch_has_no_penalty():
    engine = run(car(), *[txn(n, 8, "LCV", day=n * 2) for n in range(1, 5)])
    assert "penalty=100.00" in engine.log[2]
    assert "penalty=0.00" in engine.log[3]


def test_low_balance_then_top_up():
    engine = run(car(50), txn(1, 8), "TOPUP T1 300 2027-01-01T09:00:00", txn(2, 10))
    assert "status=DECLINED" in engine.log[0]
    assert "status=APPROVED" in engine.log[2]


def test_reversal_refunds_tag():
    engine = run(car(), txn(1, 8), "REVERSE X1 2027-01-02T08:00:00")
    assert engine.tags["T1"].balance == D("1000.00")


def test_bad_commands_are_logged_and_run_continues():
    engine = run(car(), txn(1, 8, tag="NOPE"), txn(2, 9))
    assert engine.log[0].startswith("ERROR")
    assert "status=APPROVED" in engine.log[1]
