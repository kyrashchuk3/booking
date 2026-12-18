import logging
from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from booking_app.bookings.models import Booking, BookingStatus
from booking_app.core.context import current_context

logger = logging.getLogger(__name__)


def get(booking_id: str) -> Booking | None:
    booking = current_context().db.run("bookings.get", lambda s: s.get(Booking, booking_id))
    logger.info("bookings.get: %s", "знайдено" if booking else "немає")
    return booking


def find_by_key(user_id: str, key: str) -> Booking | None:
    query = select(Booking).where(Booking.user_id == user_id, Booking.idempotency_key == key)
    found = current_context().db.run("bookings.find_by_key", lambda s: s.scalar(query))
    logger.info("bookings.find_by_key: %s", "знайдено" if found else "немає")
    return found


def add_if_free(new: Booking) -> Booking | None:
    """Повертає бронювання, раніше створене з тим самим ключем, або None, якщо час зайнято."""
    try:
        current_context().db.run("bookings.add", lambda session: session.add(new))
    except IntegrityError as error:
        constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if constraint not in ("booking_no_overlap", "booking_idempotency"):
            raise
        # Паралельний повтор порушує обидва обмеження, тому спершу шукаємо за ключем.
        key = new.idempotency_key
        existing = find_by_key(new.user_id, key) if key is not None else None
        logger.info("bookings.add_if_free: %s", "це повтор" if existing else "час зайнято")
        return existing
    logger.info("bookings.add_if_free: додано")
    return new


def cancel(booking_id: str) -> None:
    query = update(Booking).where(Booking.id == booking_id).values(status=BookingStatus.CANCELLED)
    current_context().db.run("bookings.cancel", lambda session: session.execute(query))
    logger.info("bookings.cancel: змінено")


def list_active_for_resource(resource_id: str) -> Sequence[Booking]:
    query = (
        select(Booking)
        .where(Booking.resource_id == resource_id, Booking.status == BookingStatus.ACTIVE)
        .order_by(Booking.starts_at)
    )
    found = current_context().db.run("bookings.list_resource", lambda s: s.scalars(query).all())
    logger.info("bookings.list_active_for_resource: рядків %d", len(found))
    return found


def list_for_user(user_id: str) -> Sequence[Booking]:
    query = select(Booking).where(Booking.user_id == user_id).order_by(Booking.starts_at)
    found = current_context().db.run("bookings.list_user", lambda s: s.scalars(query).all())
    logger.info("bookings.list_for_user: рядків %d", len(found))
    return found
