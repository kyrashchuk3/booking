from datetime import UTC, datetime, timedelta

import pytest

from booking_app.bookings import rules
from booking_app.core.errors import InvalidInputError

pytestmark = pytest.mark.smoke

NOW = datetime(2030, 1, 1, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)


def test_future_period_is_accepted() -> None:
    rules.check_period(NOW + HOUR, NOW + 2 * HOUR, now=NOW)


def test_reversed_period_is_rejected() -> None:
    with pytest.raises(InvalidInputError):
        rules.check_period(NOW + 2 * HOUR, NOW + HOUR, now=NOW)


def test_past_period_is_rejected() -> None:
    with pytest.raises(InvalidInputError):
        rules.check_period(NOW - HOUR, NOW + HOUR, now=NOW)
