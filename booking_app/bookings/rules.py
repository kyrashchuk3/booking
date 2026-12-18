"""Правила бронювання без бази, часу й HTTP: лише вхідні дані та рішення."""

from datetime import datetime

from booking_app.bookings.models import Booking
from booking_app.core.context import Actor
from booking_app.core.errors import ConflictError, ForbiddenError, InvalidInputError


def check_period(starts_at: datetime, ends_at: datetime, now: datetime) -> None:
    if starts_at >= ends_at:
        raise InvalidInputError("Початок має бути раніше за кінець")
    if starts_at  <= now:
        raise InvalidInputError("Не можна бронювати час у минулому")


def check_can_cancel(booking: Booking, actor: Actor) -> None:
    if booking.user_id != actor.id and not actor.is_admin:
        raise ForbiddenError("Скасувати може лише власник або адміністратор")


def check_same_request(saved: Booking, new: Booking) -> None:
    """Повтор з тим самим Idempotency-Key має описувати те саме бронювання."""
    if (saved.resource_id, saved.starts_at, saved.ends_at) != (
        new.resource_id,
        new.starts_at,
        new.ends_at,
    ):
        raise ConflictError("Цей Idempotency-Key уже використано для іншого запиту")
