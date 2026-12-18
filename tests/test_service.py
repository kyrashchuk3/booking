"""Бібліотека з підставними залежностями: без бази, HTTP і справжнього годинника."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from booking_core import (
    Actor,
    Booking,
    BookingConflictError,
    BookingForbiddenError,
    BookingNotFoundError,
    BookingService,
    BookingStatus,
    InvalidBookingError,
)

pytestmark = pytest.mark.smoke

NOW = datetime(2030, 1, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
OWNER = Actor("owner", is_admin=False)
STRANGER = Actor("stranger", is_admin=False)


class MemoryStore:
    def __init__(self) -> None:
        self.rows: dict[str, Booking] = {}
        self.writes = 0
        self.period: tuple[datetime, datetime] | None = None
        self.rival: Booking | None = None

    def get(self, booking_id: str) -> Booking | None:
        return self.rows.get(booking_id)

    def find_by_key(self, user_id: str, key: str) -> Booking | None:
        rows = self.rows.values()
        return next((b for b in rows if (b.user_id, b.idempotency_key) == (user_id, key)), None)

    def add_if_free(self, new: Booking) -> Booking | None:
        if self.rival is not None:  # паралельний запит устиг між перевіркою і записом
            return self.rival
        active = [b for b in self.rows.values() if b.status is BookingStatus.ACTIVE]
        if any(b.starts_at < new.ends_at and b.ends_at > new.starts_at for b in active):
            return None
        self.writes += 1
        self.rows[new.id] = new
        return new

    def cancel(self, booking_id: str) -> None:
        self.writes += 1
        self.rows[booking_id] = replace(self.rows[booking_id], status=BookingStatus.CANCELLED)

    def list_active(
        self, resource_id: str, period_from: datetime, period_to: datetime
    ) -> Sequence[Booking]:
        self.period = (period_from, period_to)
        return [b for b in self.rows.values() if b.resource_id == resource_id]

    def list_for_user(self, user_id: str) -> Sequence[Booking]:
        return [b for b in self.rows.values() if b.user_id == user_id]


class MissingResourceError(Exception):
    pass


class Catalog:
    def ensure_exists(self, resource_id: str) -> None:
        if resource_id == "missing":
            raise MissingResourceError

    def ensure_bookable(self, resource_id: str) -> None:
        self.ensure_exists(resource_id)

    def get_names(self, resource_ids: set[str]) -> dict[str, str]:
        return {resource_id: f"Назва {resource_id}" for resource_id in resource_ids}


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def service(store: MemoryStore) -> BookingService:
    ids = (f"b{number}" for number in count(1))
    return BookingService(store, Catalog(), now=lambda: NOW, new_id=lambda: next(ids))


def test_create_fills_every_field(service: BookingService, store: MemoryStore) -> None:
    booking = service.create(OWNER, "a101", NOW + HOUR, NOW + 2 * HOUR, "key")
    assert booking == Booking(
        id="b1",
        resource_id="a101",
        user_id="owner",
        starts_at=NOW + HOUR,
        ends_at=NOW + 2 * HOUR,
        status=BookingStatus.ACTIVE,
        created_at=NOW,
        idempotency_key="key",
    )
    assert store.rows == {"b1": booking}


def test_create_rejects_bad_input(service: BookingService, store: MemoryStore) -> None:
    with pytest.raises(InvalidBookingError):
        service.create(OWNER, "a101", NOW - HOUR, NOW + HOUR)
    with pytest.raises(MissingResourceError):
        service.create(OWNER, "missing", NOW, NOW + HOUR)
    service.create(OWNER, "a101", NOW, NOW + HOUR)
    with pytest.raises(BookingConflictError, match="зайнято"):
        service.create(STRANGER, "a101", NOW, NOW + HOUR)
    assert store.writes == 1


def test_retry_returns_first_booking(service: BookingService, store: MemoryStore) -> None:
    first = service.create(OWNER, "a101", NOW, NOW + HOUR, "key")
    assert service.create(OWNER, "a101", NOW, NOW + HOUR, "key") == first
    with pytest.raises(BookingConflictError, match="Idempotency-Key"):
        service.create(OWNER, "a101", NOW + 5 * HOUR, NOW + 6 * HOUR, "key")
    assert store.writes == 1


def test_parallel_request_with_same_key(service: BookingService, store: MemoryStore) -> None:
    first = service.create(OWNER, "a101", NOW, NOW + HOUR)
    store.rival = first
    assert service.create(OWNER, "a101", NOW, NOW + HOUR, "key") == first
    with pytest.raises(BookingConflictError, match="Idempotency-Key"):
        service.create(OWNER, "a101", NOW, NOW + 2 * HOUR, "key")


def test_cancel(service: BookingService, store: MemoryStore) -> None:
    booking = service.create(OWNER, "a101", NOW, NOW + HOUR)
    with pytest.raises(BookingForbiddenError):
        service.cancel(STRANGER, booking.id)
    with pytest.raises(BookingNotFoundError):
        service.cancel(OWNER, "missing")
    expected = replace(booking, status=BookingStatus.CANCELLED)
    assert service.cancel(OWNER, booking.id) == expected
    assert service.cancel(OWNER, booking.id) == expected
    assert store.writes == 2  # створення та одне скасування: повтор нічого не пише


def test_schedule_period(service: BookingService, store: MemoryStore) -> None:
    booking = service.create(OWNER, "a101", NOW, NOW + HOUR)
    assert service.schedule("a101") == [booking]
    assert store.period == (NOW, NOW + timedelta(days=7))
    service.schedule("a101", NOW + HOUR)
    assert store.period == (NOW + HOUR, NOW + HOUR + timedelta(days=7))
    service.schedule("a101", NOW - HOUR, NOW)
    assert store.period == (NOW - HOUR, NOW)
    with pytest.raises(InvalidBookingError):
        service.schedule("a101", NOW, NOW + timedelta(days=32))
    with pytest.raises(MissingResourceError):
        service.schedule("missing")


def test_mine_adds_resource_names(service: BookingService) -> None:
    booking = service.create(OWNER, "a101", NOW, NOW + HOUR)
    assert service.mine(OWNER) == [(booking, "Назва a101")]
    assert service.mine(STRANGER) == []


def test_default_clock_and_ids() -> None:
    service = BookingService(MemoryStore(), Catalog())
    start = datetime.now(UTC) + HOUR
    booking = service.create(OWNER, "a101", start, start + HOUR)
    assert datetime.now(UTC) - booking.created_at < timedelta(minutes=1)
    assert len(booking.id) == 36
