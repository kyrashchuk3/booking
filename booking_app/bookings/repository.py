import logging
from collections.abc import Sequence

from booking_app.bookings.models import Booking, BookingStatus
from booking_app.core.context import current_context

logger = logging.getLogger(__name__)


def _rows() -> list[Booking]:
    return list(current_context().db.tables["bookings"].values())


def get(booking_id: str) -> Booking | None:
    booking: Booking | None = current_context().db.tables["bookings"].get(booking_id)
    logger.info("bookings.get: %s", "знайдено" if booking else "немає")
    return booking


def find_by_key(user_id: str, key: str) -> Booking | None:
    found = next((b for b in _rows() if b.user_id == user_id and b.idempotency_key == key), None)
    logger.info("bookings.find_by_key: %s", "знайдено" if found else "немає")
    return found


def add_if_free(new: Booking) -> Booking | None:
    """Повертає бронювання, раніше створене з тим самим ключем, або None, якщо час зайнято."""
    db = current_context().db
    with db.lock:
        if new.idempotency_key is not None:
            existing = find_by_key(new.user_id, new.idempotency_key)
            if existing is not None:
                return existing
        busy = any(
            b.resource_id == new.resource_id
            and b.status is BookingStatus.ACTIVE
            and b.starts_at < new.ends_at
            and b.ends_at > new.starts_at
            for b in _rows()
        )
        if not busy:
            db.tables["bookings"][new.id] = new
    logger.info("bookings.add_if_free: %s", "час зайнято" if busy else "додано")
    return None if busy else new


def cancel(booking_id: str) -> None:
    with current_context().db.lock:
        current_context().db.tables["bookings"][booking_id].status = BookingStatus.CANCELLED
    logger.info("bookings.cancel: змінено")


def list_active_for_resource(resource_id: str) -> Sequence[Booking]:
    found = [
        b for b in _rows() if b.resource_id == resource_id and b.status is BookingStatus.ACTIVE
    ]
    logger.info("bookings.list_active_for_resource: рядків %d", len(found))
    return sorted(found, key=lambda b: b.starts_at)


def list_for_user(user_id: str) -> Sequence[Booking]:
    found = [b for b in _rows() if b.user_id == user_id]
    logger.info("bookings.list_for_user: рядків %d", len(found))
    return sorted(found, key=lambda b: b.starts_at)
