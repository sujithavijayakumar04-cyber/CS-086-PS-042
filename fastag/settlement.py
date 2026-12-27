"""Issuer settlement and reversals (BR-09, BR-10)."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from .pricing import ZERO, money

BANK_RATE = Decimal("0.01")
SWITCH_RATE = Decimal("0.0025")
REVERSAL_WINDOW = timedelta(hours=48)


@dataclass(frozen=True)
class Line:
    txn_id: str
    day: date
    issuer: str
    tag_amount: Decimal
    bank_fee: Decimal
    switch_fee: Decimal
    cash: Decimal

    @property
    def concessionaire(self):
        return self.tag_amount - self.bank_fee - self.switch_fee + self.cash


class Settlement:
    def __init__(self):
        self.lines = []
        self.paid = {}  # txn_id -> (time, line) for tag deductions
        self.reversed = set()
        self.disputes = []

    def record(self, txn_id, when: datetime, issuer, amount, mode):
        if amount == 0:
            return
        if mode == "TAG":
            line = Line(txn_id, when.date(), issuer, amount,
                        money(amount * BANK_RATE), money(amount * SWITCH_RATE), ZERO)
            self.paid[txn_id] = (when, line)
        else:
            line = Line(txn_id, when.date(), issuer, ZERO, ZERO, ZERO, amount)
        self.lines.append(line)

    def reverse(self, txn_id, when: datetime):
        """Returns the amount to refund to the tag (zero if it becomes a dispute)."""
        if txn_id not in self.paid:
            raise ValueError(f"{txn_id} has no tag deduction to reverse")
        if txn_id in self.reversed:
            raise ValueError(f"{txn_id} is already reversed")
        paid_at, line = self.paid[txn_id]
        if when < paid_at:
            raise ValueError("reversal is earlier than the transaction")
        if when - paid_at > REVERSAL_WINDOW:
            self.disputes.append(txn_id)
            return ZERO
        self.reversed.add(txn_id)
        self.lines.append(Line(txn_id, when.date(), line.issuer, -line.tag_amount,
                               -line.bank_fee, -line.switch_fee, ZERO))
        return line.tag_amount

    def daily(self, day):
        """Totals for each issuer on one day."""
        report = {}
        for line in self.lines:
            if line.day != day:
                continue
            row = report.setdefault(line.issuer, dict.fromkeys(
                ("tag_amount", "bank_fee", "switch_fee", "cash", "concessionaire"), ZERO))
            for key in row:
                row[key] += getattr(line, key)
        return report
