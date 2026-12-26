from datetime import datetime, timedelta
from decimal import Decimal as D

from fastag.models import Plaza, Tag, TagStatus, Transaction, VehicleClass as V
from fastag.pricing import History, price

NOON = datetime(2027, 1, 30, 12, 0)
PLAZA = Plaza("P1", 4, D(60), {V.CAR: D(85), V.LCV: D(140), V.BUS_TRUCK: D(285)})


def run(cls=V.CAR, avc=None, at=NOON, status=TagStatus.ACTIVE, queue=False,
        resident=False, **history):
    tag = Tag("T1", cls, "HDFC", D(500), status)
    if resident:
        tag.resident_plaza, tag.resident_km = "P1", D(20)
    txn = Transaction("X1", "T1", "P1", "L1", avc or cls, at, 11 if queue else 0, queue)
    return price(tag, PLAZA, txn, History(**history))


def test_single_fare():
    assert run().total == D("85.00")


def test_higher_class_adds_penalty():
    assert run(avc=V.LCV).total == D("240.00")


def test_lower_class_charges_tag_class():
    assert run(cls=V.LCV, avc=V.CAR).total == D("140.00")


def test_return_at_exactly_24_hours():
    assert run(return_anchor=NOON - timedelta(hours=24)).total == D("42.50")


def test_return_after_24_hours():
    assert run(return_anchor=NOON - timedelta(hours=24, seconds=1)).total == D("85.00")


def test_third_mismatch_on_day_30_is_penalised():
    earlier = [NOON - timedelta(days=29), NOON - timedelta(days=1)]
    assert run(avc=V.LCV, mismatch_times=earlier).penalty == D("100.00")


def test_flagged_tag_has_no_penalty():
    quote = run(avc=V.LCV, reverify=True)
    assert quote.total == D("140.00")


def test_night_starts_at_22():
    assert run(cls=V.BUS_TRUCK, at=NOON.replace(hour=22)).total == D("256.50")


def test_night_ends_at_6():
    assert run(cls=V.BUS_TRUCK, at=NOON.replace(hour=6)).total == D("285.00")


def test_pass_is_used_before_return():
    quote = run(pass_journeys=1, return_anchor=NOON)
    assert quote.uses_pass and not quote.uses_return and quote.total == 0


def test_resident_car_is_free_but_not_commercial():
    assert run(resident=True).total == 0
    assert run(cls=V.LCV, resident=True).total == D("140.00")


def test_hotlisted_is_rejected():
    assert run(status=TagStatus.HOTLISTED, queue=True).status == "REJECTED"


def test_blacklist_beats_waiver():
    quote = run(status=TagStatus.BLACKLISTED, queue=True)
    assert quote.payment_mode == "CASH" and quote.total == D("170.00")


def test_queue_waiver():
    assert run(queue=True).status == "WAIVED"
