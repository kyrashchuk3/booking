"""Бібліотека з підставними залежностями: без бази, HTTP і справжнього годинника."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from itertools import count

import pytest
from booking_core import (
    OCCUPYING,
    Actor,
    Booking,
    BookingConflictError,
    BookingForbiddenError,
    BookingNotFoundError,
    BookingService,
    BookingStatus,
    InvalidBookingError,
    WorkingHours,
)

pytestmark = pytest.mark.smoke

NOW = datetime(2030, 1, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
OWNER = Actor("owner", is_admin=False)
STRANGER = Actor("stranger", is_admin=False)
TEACHER = Actor("teacher", is_admin=True)


class Hours:
    """Робочі години, які тест може змінити."""

    def __init__(self) -> None:
        self.value = WorkingHours(frozenset({0, 1, 2, 3, 4}), time(0), time.max, UTC)

    def get(self) -> WorkingHours:
        return self.value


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
        active = [b for b in self.rows.values() if b.status in OCCUPYING]
        if any(b.starts_at < new.ends_at and b.ends_at > new.starts_at for b in active):
            return None
        self.writes += 1
        self.rows[new.id] = new
        return new

    def set_status(self, booking_id: str, status: BookingStatus) -> None:
        self.writes += 1
        self.rows[booking_id] = replace(self.rows[booking_id], status=status)

    def release_key(self, booking_id: str) -> None:
        self.writes += 1
        self.rows[booking_id] = replace(self.rows[booking_id], idempotency_key=None)

    def list_pending(self) -> Sequence[Booking]:
        return [b for b in self.rows.values() if b.status is BookingStatus.PENDING]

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
def hours() -> Hours:
    return Hours()


@pytest.fixture
def service(store: MemoryStore, hours: Hours) -> BookingService:
    ids = (f"b{number}" for number in count(1))
    return BookingService(store, Catalog(), hours, now=lambda: NOW, new_id=lambda: next(ids))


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
    service = BookingService(MemoryStore(), Catalog(), Hours())
    # Найближчий понеділок опівдні: тест не залежить від того, коли його запускають.
    today = datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0)
    start = today + timedelta(days=7 - today.weekday())
    booking = service.create(OWNER, "a101", start, start + HOUR)
    assert datetime.now(UTC) - booking.created_at < timedelta(minutes=1)
    assert len(booking.id) == 36


def test_outside_working_hours_waits_for_teacher(service: BookingService, hours: Hours) -> None:
    hours.value = WorkingHours(frozenset({1}), time(13), time(16), UTC)  # NOW — вівторок 12:00
    pending = service.create(OWNER, "a101", NOW, NOW + HOUR)
    assert pending.status is BookingStatus.PENDING
    with pytest.raises(BookingConflictError, match="зайнято"):
        service.create(STRANGER, "a101", NOW, NOW + HOUR)
    inside = service.create(OWNER, "a101", NOW + HOUR, NOW + 2 * HOUR)
    assert inside.status is BookingStatus.ACTIVE


def test_teacher_reviews_requests(
    service: BookingService, store: MemoryStore, hours: Hours
) -> None:
    hours.value = WorkingHours(frozenset({1}), time(14), time(16), UTC)  # до 14:00 заявки
    first = service.create(OWNER, "a101", NOW, NOW + HOUR)
    second = service.create(OWNER, "a101", NOW + HOUR, NOW + 2 * HOUR)
    with pytest.raises(BookingForbiddenError):
        service.pending(OWNER)
    with pytest.raises(BookingForbiddenError):
        service.approve(OWNER, first.id)
    assert service.pending(TEACHER) == [first, second]
    assert service.approve(TEACHER, first.id).status is BookingStatus.ACTIVE
    assert service.reject(TEACHER, second.id).status is BookingStatus.REJECTED
    assert store.rows[first.id].status is BookingStatus.ACTIVE
    assert store.rows[second.id].status is BookingStatus.REJECTED
    assert service.pending(TEACHER) == []
    with pytest.raises(BookingConflictError, match="не очікує"):
        service.approve(TEACHER, second.id)
    with pytest.raises(BookingNotFoundError):
        service.reject(TEACHER, "missing")
    # Відхилена заявка звільняє час, а скасування її вже не змінює.
    assert service.cancel(OWNER, second.id).status is BookingStatus.REJECTED
    retry = service.create(STRANGER, "a101", NOW + HOUR, NOW + 2 * HOUR)
    assert retry.status is BookingStatus.PENDING


def test_weekend_is_rejected(service: BookingService) -> None:
    saturday = NOW + timedelta(days=4)
    with pytest.raises(InvalidBookingError, match="вихідні"):
        service.create(OWNER, "a101", saturday, saturday + HOUR)


def test_key_expires_after_24_hours(store: MemoryStore, hours: Hours) -> None:
    clock = [NOW]
    ids = (f"b{number}" for number in count(1))
    service = BookingService(
        store, Catalog(), hours, now=lambda: clock[0], new_id=lambda: next(ids)
    )
    first = service.create(OWNER, "a101", NOW + HOUR, NOW + 2 * HOUR, "key")
    clock[0] = NOW + timedelta(hours=24)  # ще діє: повертається перше бронювання
    assert service.create(OWNER, "a101", NOW + HOUR, NOW + 2 * HOUR, "key") == first
    clock[0] = NOW + timedelta(hours=24, microseconds=1)
    later = NOW + timedelta(days=1, hours=1)
    second = service.create(OWNER, "a102", later, later + HOUR, "key")
    assert second.id != first.id
    assert store.rows[first.id].idempotency_key is None
    assert store.rows[second.id].idempotency_key == "key"
