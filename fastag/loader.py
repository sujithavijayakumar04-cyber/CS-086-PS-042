"""Reads a command file and turns each line into a model object."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

from .models import (PassPurchase, Plaza, Reversal, Tag, TagStatus, TopUp,
                     Transaction, VehicleClass)


class CommandError(ValueError):
    """A line in the command file is invalid."""


CLASS_NAMES = {"3_AXLE": "AXLE_3", "4-6_AXLE": "AXLE_4_6"}


def vehicle_class(text):
    try:
        return VehicleClass[CLASS_NAMES.get(text, text)]
    except KeyError:
        raise CommandError(f"unknown vehicle class '{text}'")


def amount(text):
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise CommandError(f"'{text}' is not a number")
    if not value.is_finite() or value < 0:
        raise CommandError(f"'{text}' must be zero or more")
    return value


def when(text):
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        raise CommandError(f"'{text}' is not a date-time")


def options(parts):
    return dict(part.split("=", 1) for part in parts if "=" in part)


def parse_line(line):
    """Return (command_name, object), or None for blanks and comments."""
    parts = line.split()
    if not parts or parts[0].startswith("#"):
        return None
    name, args = parts[0].upper(), parts[1:]
    try:
        if name == "PLAZA":
            opts = options(args[1:])
            obj = Plaza(args[0], int(opts["lanes"]), amount(opts["nearest_km"]))
        elif name == "TARIFF":
            plaza_id, cls, fare = args
            obj = (plaza_id, vehicle_class(cls), amount(fare))
        elif name == "TAG":
            tag_id, cls, issuer, balance, status = args[:5]
            obj = Tag(tag_id, vehicle_class(cls), issuer, amount(balance),
                      TagStatus(status))
            if "resident" in options(args[5:]):
                plaza_id, km = options(args[5:])["resident"].split(":")
                obj.resident_plaza, obj.resident_km = plaza_id, amount(km)
        elif name == "TXN":
            txn_id, tag_id, plaza_id, lane, cls, time = args[:6]
            opts = options(args[6:])
            if opts["flag"] not in ("Y", "N"):
                raise CommandError("flag must be Y or N")
            obj = Transaction(txn_id, tag_id, plaza_id, lane,
                              vehicle_class(cls), when(time),
                              int(opts["queue"]), opts["flag"] == "Y")
        elif name == "TOPUP":
            tag_id, value, time = args
            obj = TopUp(tag_id, amount(value), when(time))
        elif name == "PASS":
            tag_id, plaza_id, time = args
            obj = PassPurchase(tag_id, plaza_id, when(time))
        elif name == "REVERSE":
            txn_id, time = args
            obj = Reversal(txn_id, when(time))
        else:
            raise CommandError(f"unknown command '{name}'")
    except CommandError:
        raise
    except (IndexError, KeyError, ValueError):
        raise CommandError(f"missing or malformed field in {name}")
    return name, obj


def load(path):
    commands = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            try:
                parsed = parse_line(line)
            except CommandError as error:
                raise CommandError(f"line {number}: {error}")
            if parsed:
                commands.append(parsed)
    return commands
