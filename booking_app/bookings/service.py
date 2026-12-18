from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from booking_app.bookings.models import Booking, BookingStatus
from booking_app.core.errors import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
)
from booking_app.resources.service import ensure_bookable
from booking_app.users.service import Actor


def create(
    session: Session, actor: Actor, resource_id: str, starts_at: datetime, ends_at: datetime
) -> Booking:
    if starts_at >= ends_at:
        raise InvalidInputError("Початок має бути раніше за кінець")
    if starts_at < datetime.now(UTC):
        raise InvalidInputError("Не можна бронювати час у минулому")
    ensure_bookable(session, resource_id)

    # Проміжок [початок, кінець): 10:00-11:00 і 11:00-12:00 не перетинаються.
    overlap = select(Booking.id).where(
        Booking.resource_id == resource_id,
        Booking.status == BookingStatus.ACTIVE,
        Booking.starts_at < ends_at,
        Booking.ends_at > starts_at,
    )
    if session.scalars(overlap.limit(1)).first() is not None:
        raise ConflictError("Цей час уже зайнято")

    booking = Booking(
        resource_id=resource_id, user_id=actor.id, starts_at=starts_at, ends_at=ends_at
    )
    session.add(booking)
    session.commit()
    return booking


def cancel(session: Session, actor: Actor, booking_id: str) -> Booking:
    """Повторне скасування нічого не змінює."""
    booking = session.get(Booking, booking_id)
    if booking is None:
        raise NotFoundError("Бронювання не знайдено")
    if booking.user_id != actor.id and not actor.is_admin:
        raise ForbiddenError("Скасувати може лише власник або адміністратор")
    booking.status = BookingStatus.CANCELLED
    session.commit()
    return booking


def list_for_resource(session: Session, resource_id: str) -> Sequence[Booking]:
    query = (
        select(Booking)
        .where(Booking.resource_id == resource_id, Booking.status == BookingStatus.ACTIVE)
        .order_by(Booking.starts_at)
    )
    return session.scalars(query).all()
