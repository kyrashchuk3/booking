"""Unit-тести правил: усі гілки та межі, без бази й HTTP."""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from booking_core import (
    Actor,
    Booking,
    BookingConflictError,
    BookingForbiddenError,
    BookingStatus,
    InvalidBookingError,
    WorkingHours,
    rules,
)

pytestmark = pytest.mark.smoke

NOW = datetime(2030, 1, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
TICK = timedelta(microseconds=1)


def booking(resource_id: str = "m", start: datetime = NOW, end: datetime = NOW + HOUR) -> Booking:
    return Booking(
        id="b1",
        resource_id=resource_id,
        user_id="member",
        starts_at=start,
        ends_at=end,
        status=BookingStatus.ACTIVE,
        created_at=NOW,
        idempotency_key=None,
    )


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(NOW, NOW + TICK, id="починається зараз, найкоротша тривалість"),
        pytest.param(NOW + HOUR, NOW + 2 * HOUR, id="у майбутньому"),
    ],
)
def test_valid_period(start: datetime, end: datetime) -> None:
    rules.check_period(start, end, now=NOW)


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        pytest.param(NOW + HOUR, NOW + HOUR, "раніше за кінець", id="нульова тривалість"),
        pytest.param(NOW + 2 * HOUR, NOW + HOUR, "раніше за кінець", id="кінець перед початком"),
        pytest.param(NOW - TICK, NOW + HOUR, "у минулому", id="щойно минуло"),
        pytest.param(NOW - 2 * HOUR, NOW - HOUR, "у минулому", id="давно минуло"),
    ],
)
def test_invalid_period(start: datetime, end: datetime, message: str) -> None:
    with pytest.raises(InvalidBookingError, match=message):
        rules.check_period(start, end, now=NOW)


def test_owner_can_cancel() -> None:
    # Рядок з бази й рядок із заголовка рівні, але це різні об'єкти в пам'яті.
    same_text = "".join(["mem", "ber"])
    rules.check_can_cancel(booking(), Actor(id=same_text, is_admin=False))


@pytest.mark.parametrize("stranger", ["a-before-member", "z-after-member"])
def test_only_admin_can_cancel_foreign_booking(stranger: str) -> None:
    rules.check_can_cancel(booking(), Actor(id=stranger, is_admin=True))
    with pytest.raises(BookingForbiddenError):
        rules.check_can_cancel(booking(), Actor(id=stranger, is_admin=False))


def test_same_request_is_accepted() -> None:
    rules.check_same_request(booking(), booking())


@pytest.mark.parametrize(
    "other",
    [
        pytest.param(lambda: booking(resource_id="a"), id="інший ресурс, менший"),
        pytest.param(lambda: booking(resource_id="z"), id="інший ресурс, більший"),
        pytest.param(lambda: booking(start=NOW + TICK), id="інший початок"),
        pytest.param(lambda: booking(end=NOW + 2 * HOUR), id="інший кінець"),
    ],
)
def test_different_request_is_rejected(other: Callable[[], Booking]) -> None:
    with pytest.raises(BookingConflictError):
        rules.check_same_request(booking(), other())


def test_schedule_period_limits() -> None:
    rules.check_schedule_period(NOW, NOW + TICK)
    rules.check_schedule_period(NOW, NOW + timedelta(days=31))
    for end in (NOW, NOW - HOUR, NOW + timedelta(days=31) + TICK):
        with pytest.raises(InvalidBookingError):
            rules.check_schedule_period(NOW, end)


KYIV = ZoneInfo("Europe/Kyiv")
# Типові години зі spec.md: четвер і п'ятниця, 10:00–16:00 за Києвом.
HOURS = WorkingHours(frozenset({3, 4}), time(10), time(16), KYIV)


def kyiv(day: int, hour: int, minute: int = 0) -> datetime:
    """Січень 2030: 3-тє — четвер, 4-те — п'ятниця, 5-те — субота."""
    return datetime(2030, 1, day, hour, minute, tzinfo=KYIV)


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(kyiv(3, 10), kyiv(3, 16), id="рівно від відкриття до закриття"),
        pytest.param(kyiv(4, 12), kyiv(4, 13), id="п'ятниця всередині"),
        pytest.param(kyiv(3, 10).astimezone(UTC), kyiv(3, 11).astimezone(UTC), id="час в UTC"),
    ],
)
def test_inside_working_hours_is_active(start: datetime, end: datetime) -> None:
    assert rules.decide_status(start, end, HOURS) is BookingStatus.ACTIVE


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(kyiv(3, 10) - TICK, kyiv(3, 11), id="мить до відкриття"),
        pytest.param(kyiv(3, 15), kyiv(3, 16) + TICK, id="мить після закриття"),
        pytest.param(kyiv(2, 12), kyiv(2, 13), id="середа не робочий день"),
        pytest.param(kyiv(3, 15), kyiv(4, 11), id="через ніч"),
        pytest.param(kyiv(4, 22), kyiv(5, 0), id="закінчується опівночі перед суботою"),
    ],
)
def test_outside_working_hours_is_pending(start: datetime, end: datetime) -> None:
    assert rules.decide_status(start, end, HOURS) is BookingStatus.PENDING


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(kyiv(5, 12), kyiv(5, 13), id="субота"),
        pytest.param(kyiv(6, 12), kyiv(6, 13), id="неділя"),
        pytest.param(kyiv(4, 23), kyiv(5, 0) + TICK, id="заходить у суботу на мить"),
        pytest.param(kyiv(4, 12), kyiv(7, 12), id="через вихідні"),
        pytest.param(kyiv(5, 1).astimezone(UTC), kyiv(5, 2).astimezone(UTC), id="субота за Києвом"),
    ],
)
def test_weekend_is_forbidden(start: datetime, end: datetime) -> None:
    with pytest.raises(InvalidBookingError, match="вихідні"):
        rules.decide_status(start, end, HOURS)


def test_only_teacher_reviews() -> None:
    rules.check_can_review(Actor("teacher", is_admin=True))
    with pytest.raises(BookingForbiddenError):
        rules.check_can_review(Actor("student", is_admin=False))


@pytest.mark.parametrize("status", list(BookingStatus))
def test_only_pending_can_be_reviewed(status: BookingStatus) -> None:
    item = replace(booking(), status=status)
    if status is BookingStatus.PENDING:
        rules.check_pending(item)
    else:
        with pytest.raises(BookingConflictError, match="не очікує"):
            rules.check_pending(item)


def test_key_lifetime_is_24_hours() -> None:
    saved = booking()  # створено в NOW
    assert not rules.key_expired(saved, NOW + timedelta(hours=24))
    assert rules.key_expired(saved, NOW + timedelta(hours=24) + TICK)


@pytest.mark.parametrize("hours", [1, 23])
def test_young_key_is_still_valid(hours: int) -> None:
    """Мутант `>` → `!=` у key_expired вижив: молодший за 24 год ключ ніхто не перевіряв."""
    saved = booking()  # створено в NOW
    assert not rules.key_expired(saved, NOW + timedelta(hours=hours))
