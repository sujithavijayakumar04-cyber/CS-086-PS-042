"""Core data types for the FASTag engine."""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum, IntEnum


class VehicleClass(IntEnum):
    # The numbers give the order used for AVC mismatch (BR-05).
    CAR = 1
    LCV = 2
    BUS_TRUCK = 3
    AXLE_3 = 4
    AXLE_4_6 = 5
    OVERSIZE = 6

    @property
    def is_commercial(self) -> bool:
        return self is not VehicleClass.CAR


class TagStatus(Enum):
    ACTIVE = "ACTIVE"
    LOW_BALANCE = "LOW_BALANCE"
    BLACKLISTED = "BLACKLISTED"
    HOTLISTED = "HOTLISTED"


@dataclass
class Plaza:
    plaza_id: str
    lanes: int
    nearest_km: Decimal
    tariffs: dict = field(default_factory=dict)  # VehicleClass -> Decimal


@dataclass
class Tag:
    tag_id: str
    vehicle_class: VehicleClass
    issuer: str
    balance: Decimal
    status: TagStatus
    resident_plaza: str | None = None
    resident_km: Decimal | None = None


@dataclass(frozen=True)
class Transaction:
    txn_id: str
    tag_id: str
    plaza_id: str
    lane: str
    avc_class: VehicleClass
    time: datetime
    queue_secs: int
    queue_flag: bool  # True when the queue is longer than 100 m


@dataclass(frozen=True)
class TopUp:
    tag_id: str
    amount: Decimal
    time: datetime


@dataclass(frozen=True)
class PassPurchase:
    tag_id: str
    plaza_id: str
    time: datetime


@dataclass(frozen=True)
class Reversal:
    txn_id: str
    time: datetime
