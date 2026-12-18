from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class BookingStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Actor:
    """Хто виконує дію."""

    id: str
    is_admin: bool


@dataclass(frozen=True, slots=True)
class Booking:
    id: str
    resource_id: str
    user_id: str
    starts_at: datetime
    ends_at: datetime
    status: BookingStatus
    created_at: datetime
    idempotency_key: str | None
