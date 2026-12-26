"""Decides what one crossing costs. Changes nothing: the engine applies the result."""
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from .models import TagStatus

MISMATCH_PENALTY = Decimal("100")
RETURN_WINDOW = timedelta(hours=24)
NIGHT_START, NIGHT_END = time(22, 0), time(6, 0)
ZERO = Decimal("0.00")


@dataclass
class History:
    """What has already happened to this tag."""
    return_anchor: datetime | None = None  # first crossing at this plaza, not yet returned
    mismatch_times: list = field(default_factory=list)
    reverify: bool = False
    pass_journeys: int = 0  # unexpired journeys left at this plaza


@dataclass
class Quote:
    status: str = "APPROVED"  # APPROVED, REJECTED or WAIVED
    payment_mode: str = "TAG"  # TAG, CASH or NONE
    charged_class: object = None
    fare: Decimal = ZERO
    discount: Decimal = ZERO
    penalty: Decimal = ZERO
    mismatch: bool = False
    uses_pass: bool = False
    uses_return: bool = False
    rules: list = field(default_factory=list)

    @property
    def total(self):
        return self.fare - self.discount + self.penalty


def money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def recent_mismatches(times, now):
    """Mismatches in the 30-day window, counting today as day 30."""
    return sum(1 for t in times if 0 <= (now.date() - t.date()).days <= 29)


def is_night(moment):
    return moment.time() >= NIGHT_START or moment.time() < NIGHT_END


def is_resident(tag, plaza, charged_class):
    return (tag.resident_plaza == plaza.plaza_id and tag.resident_km <= 20
            and not charged_class.is_commercial)


def price(tag, plaza, txn, history):
    # 1. Stolen tag: barrier stays down.
    if tag.status is TagStatus.HOTLISTED:
        return Quote(status="REJECTED", payment_mode="NONE", rules=["BR-07"])

    # 2. Which class to charge (BR-05).
    quote = Quote(mismatch=txn.avc_class != tag.vehicle_class)
    flagged = history.reverify or recent_mismatches(history.mismatch_times, txn.time) >= 3
    if flagged:
        quote.charged_class = txn.avc_class
        quote.rules.append("BR-05")
    else:
        quote.charged_class = max(tag.vehicle_class, txn.avc_class)
        if quote.mismatch:
            quote.rules.append("BR-05")
    if quote.charged_class not in plaza.tariffs:
        raise ValueError(f"no tariff for {quote.charged_class.name} at {plaza.plaza_id}")
    single = plaza.tariffs[quote.charged_class]

    # 3. Blacklisted: double cash, no discounts.
    if tag.status is TagStatus.BLACKLISTED:
        quote.payment_mode = "CASH"
        quote.fare = money(single * 2)
        quote.rules.append("BR-07")
        return quote

    # 4. Long queue: free.
    if txn.queue_secs > 10 and txn.queue_flag:
        quote.status, quote.payment_mode = "WAIVED", "NONE"
        quote.rules.append("BR-11")
        return quote

    penalty = MISMATCH_PENALTY if txn.avc_class > tag.vehicle_class and not flagged else ZERO

    # 5 to 8. Pass, resident, return, night.
    if history.pass_journeys > 0:
        quote.uses_pass = True
        quote.rules.append("BR-03")
    elif is_resident(tag, plaza, quote.charged_class):
        quote.rules.append("BR-04")
    else:
        quote.fare = money(single)
        quote.rules.append("BR-01")
        anchor = history.return_anchor
        if anchor and timedelta(0) <= txn.time - anchor <= RETURN_WINDOW:
            quote.uses_return = True
            quote.discount = money(single / 2)
            quote.rules.append("BR-02")
        if quote.charged_class.is_commercial and is_night(txn.time):
            quote.discount += money((quote.fare - quote.discount) / 10)
            quote.rules.append("BR-08")

    # 9. Penalty is added after all discounts.
    quote.penalty = money(penalty)
    return quote
