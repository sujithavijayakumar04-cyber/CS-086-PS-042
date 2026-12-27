"""Runs commands in order and keeps everything that changes between crossings."""
import sys
from datetime import timedelta
from decimal import Decimal

from .accounts import collect, top_up
from .loader import load, parse_line
from .pricing import RETURN_WINDOW, History, Quote, money, price, recent_mismatches
from .settlement import Settlement

RESIDENT_CHARGE = Decimal("340")
MONTH = timedelta(days=30)
PASS_JOURNEYS = 50


class Engine:
    def __init__(self):
        self.plazas, self.tags = {}, {}
        self.windows = {}         # (tag, plaza) -> [first crossing, return used]
        self.passes = {}          # (tag, plaza) -> [[bought_at, journeys_left]]
        self.mismatches = {}      # tag -> [times]
        self.reverify = set()
        self.resident_paid = {}   # tag -> (paid_at, txn_id)
        self.transactions = {}    # txn_id -> tag_id
        self.settlement = Settlement()
        self.log = []

    def run(self, commands):
        for name, obj in commands:
            try:
                getattr(self, "do_" + name.lower())(obj)
            except ValueError as error:
                self.log.append(f"ERROR {name}: {error}")
        return self.log

    def find(self, table, key, what):
        if key not in table:
            raise ValueError(f"unknown {what} {key}")
        return table[key]

    def do_plaza(self, plaza):
        if plaza.plaza_id in self.plazas:
            raise ValueError(f"plaza {plaza.plaza_id} already exists")
        self.plazas[plaza.plaza_id] = plaza

    def do_tariff(self, row):
        plaza_id, cls, fare = row
        self.find(self.plazas, plaza_id, "plaza").tariffs[cls] = fare

    def do_tag(self, tag):
        if tag.tag_id in self.tags:
            raise ValueError(f"tag {tag.tag_id} already exists")
        self.tags[tag.tag_id] = tag

    def usable_pass(self, key, now):
        for item in self.passes.get(key, []):
            if item[1] > 0 and timedelta(0) <= now - item[0] <= MONTH:
                return item
        return None

    def do_txn(self, txn):
        if txn.txn_id in self.transactions:
            raise ValueError(f"duplicate transaction {txn.txn_id}")
        tag = self.find(self.tags, txn.tag_id, "tag")
        plaza = self.find(self.plazas, txn.plaza_id, "plaza")
        key = (tag.tag_id, plaza.plaza_id)

        window = self.windows.get(key)
        if window and txn.time - window[0] > RETURN_WINDOW:
            window = None
        ticket = self.usable_pass(key, txn.time)
        history = History(
            return_anchor=window[0] if window and not window[1] else None,
            mismatch_times=self.mismatches.get(tag.tag_id, []),
            reverify=tag.tag_id in self.reverify,
            pass_journeys=ticket[1] if ticket else 0)
        quote = price(tag, plaza, txn, history)

        # BR-04: the monthly charge is taken at the first crossing of each period.
        charge_resident = False
        if "BR-04" in quote.rules:
            paid = self.resident_paid.get(tag.tag_id)
            if not paid or txn.time - paid[0] >= MONTH:
                quote.fare, charge_resident = money(RESIDENT_CHARGE), True

        status, mode, amount = collect(tag, quote)
        self.transactions[txn.txn_id] = tag.tag_id

        if status != "REJECTED" and quote.mismatch:
            times = self.mismatches.setdefault(tag.tag_id, [])
            times.append(txn.time)
            if recent_mismatches(times, txn.time) >= 3:
                self.reverify.add(tag.tag_id)
        if status == "APPROVED":
            if quote.uses_pass:
                ticket[1] -= 1
            if charge_resident:
                self.resident_paid[tag.tag_id] = (txn.time, txn.txn_id)
        if status in ("APPROVED", "DECLINED"):
            if window is None:
                self.windows[key] = [txn.time, False]
            elif quote.uses_return:
                window[1] = True

        self.settlement.record(txn.txn_id, txn.time, tag.issuer, amount, mode)
        self.log.append(
            f"{txn.txn_id} {tag.tag_id} {plaza.plaza_id} fee={money(quote.fare)} "
            f"discount={money(quote.discount)} penalty={money(quote.penalty)} "
            f"status={status} mode={mode} paid={money(amount)} "
            f"rules={','.join(quote.rules) or '-'}")

    def do_pass(self, buy):
        tag = self.find(self.tags, buy.tag_id, "tag")
        plaza = self.find(self.plazas, buy.plaza_id, "plaza")
        if tag.vehicle_class not in plaza.tariffs:
            raise ValueError("no tariff for this class")
        cost = money(plaza.tariffs[tag.vehicle_class] * PASS_JOURNEYS * 2 / 3)
        if tag.status.value != "ACTIVE" or tag.balance < cost:
            raise ValueError(f"pass for {tag.tag_id} refused (needs Rs {cost} on an active tag)")
        status, mode, amount = collect(tag, Quote(fare=cost))
        self.passes.setdefault((tag.tag_id, plaza.plaza_id), []).append([buy.time, PASS_JOURNEYS])
        self.settlement.record(f"PASS-{len(self.log)}", buy.time, tag.issuer, amount, mode)
        self.log.append(f"PASS {tag.tag_id} {plaza.plaza_id} paid={amount}")

    def do_topup(self, item):
        tag = self.find(self.tags, item.tag_id, "tag")
        top_up(tag, item.amount)
        self.log.append(f"TOPUP {tag.tag_id} balance={money(tag.balance)} status={tag.status.value}")

    def do_reverse(self, item):
        tag = self.tags[self.find(self.transactions, item.txn_id, "transaction")]
        refund = self.settlement.reverse(item.txn_id, item.time)
        if refund == 0:
            self.log.append(f"REVERSE {item.txn_id} DISPUTE")
            return
        tag.balance += refund
        if self.resident_paid.get(tag.tag_id, (None, None))[1] == item.txn_id:
            del self.resident_paid[tag.tag_id]
        self.log.append(f"REVERSE {item.txn_id} refunded={refund}")

    def report(self):
        lines = []
        for day in sorted({line.day for line in self.settlement.lines}):
            for issuer, row in sorted(self.settlement.daily(day).items()):
                totals = " ".join(f"{key}={value}" for key, value in row.items())
                lines.append(f"{day} {issuer} {totals}")
        return lines


def main(path):
    engine = Engine()
    print("DECISION LOG")
    print("\n".join(engine.run(load(path))))
    print("\nDAILY SETTLEMENT")
    print("\n".join(engine.report()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: py -m fastag.engine <command file>")
    try:
        main(sys.argv[1])
    except (OSError, ValueError) as error:
        sys.exit(f"error: {error}")
