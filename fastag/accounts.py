"""Tag balance, low-balance handling and top-up (BR-06, BR-12)."""
from decimal import Decimal

from .models import TagStatus, VehicleClass

MIN_TOPUP = Decimal("100")


def threshold(tag):
    return Decimal("200") if tag.vehicle_class is VehicleClass.CAR else Decimal("500")


def collect(tag, quote):
    """Take payment for a quote. Returns (status, payment_mode, amount_paid)."""
    if quote.payment_mode != "TAG" or quote.total == 0:
        return quote.status, quote.payment_mode, quote.total
    if tag.status is TagStatus.LOW_BALANCE or tag.balance < quote.total:
        tag.status = TagStatus.LOW_BALANCE
        return "DECLINED", "CASH", quote.total * 2
    tag.balance -= quote.total
    return quote.status, "TAG", quote.total


def top_up(tag, value):
    if value < MIN_TOPUP:
        raise ValueError(f"minimum top-up is Rs {MIN_TOPUP}")
    tag.balance += value
    if tag.status is TagStatus.LOW_BALANCE and tag.balance > threshold(tag):
        tag.status = TagStatus.ACTIVE
