"""Правила бронювання: лише вхідні дані та рішення."""

from datetime import datetime, timedelta

from booking_core.errors import (
    BookingConflictError,
    BookingForbiddenError,
    InvalidBookingError,
)
from booking_core.model import Actor, Booking

MAX_SCHEDULE = timedelta(days=31)


def check_period(starts_at: datetime, ends_at: datetime, now: datetime) -> None:
    if starts_at >= ends_at:
        raise InvalidBookingError("Початок має бути раніше за кінець")
    if starts_at < now:
        raise InvalidBookingError("Не можна бронювати час у минулому")


def check_schedule_period(period_from: datetime, period_to: datetime) -> None:
    """Межа не дає одному запиту прочитати всю історію ресурсу."""
    if period_from >= period_to:
        raise InvalidBookingError("Початок має бути раніше за кінець")
    if period_to - period_from > MAX_SCHEDULE:
        raise InvalidBookingError("Розклад можна отримати не більше ніж за 31 день")


def check_can_cancel(booking: Booking, actor: Actor) -> None:
    if booking.user_id != actor.id and not actor.is_admin:
        raise BookingForbiddenError("Скасувати може лише власник або адміністратор")


def check_same_request(saved: Booking, new: Booking) -> None:
    """Повтор з тим самим Idempotency-Key має описувати те саме бронювання."""
    if (saved.resource_id, saved.starts_at, saved.ends_at) != (
        new.resource_id,
        new.starts_at,
        new.ends_at,
    ):
        raise BookingConflictError("Цей Idempotency-Key уже використано для іншого запиту")
