"""Unit-тести правил: усі гілки та межі, без бази й HTTP."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from booking_core import (
    Actor,
    Booking,
    BookingConflictError,
    BookingForbiddenError,
    BookingStatus,
    InvalidBookingError,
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
