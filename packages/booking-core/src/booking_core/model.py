from dataclasses import dataclass
from datetime import datetime, time, tzinfo
from enum import StrEnum


class BookingStatus(StrEnum):
    ACTIVE = "active"
    PENDING = "pending"  # поза робочими годинами: чекає на рішення викладача
    REJECTED = "rejected"
    CANCELLED = "cancelled"


# Ці статуси займають час: на нього не можна поставити інше бронювання.
OCCUPYING = (BookingStatus.ACTIVE, BookingStatus.PENDING)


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


@dataclass(frozen=True)
class WorkingHours:
    """Коли бронювання стає активним одразу. Налаштовує викладач."""

    days: frozenset[int]  # 0 — понеділок, 6 — неділя
    opens: time
    closes: time
    zone: tzinfo
