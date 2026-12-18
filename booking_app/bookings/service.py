from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

from booking_app.bookings import repository, rules
from booking_app.bookings.models import Booking, BookingStatus
from booking_app.core.context import current_actor
from booking_app.core.errors import ConflictError, NotFoundError
from booking_app.resources import service as resources


def create(
    resource_id: str, starts_at: datetime, ends_at: datetime, idempotency_key: str | None
) -> Booking:
    actor = current_actor()
    new = Booking(
        id=str(uuid4()),
        resource_id=resource_id,
        user_id=actor.id,
        starts_at=starts_at,
        ends_at=ends_at,
        status=BookingStatus.ACTIVE,
        created_at=datetime.now(UTC),
        idempotency_key=idempotency_key,
    )
    # Повтор перевіряємо першим: він має вдатися, навіть якщо час уже минув
    # або ресурс відтоді вивели з користування.
    if idempotency_key is not None:
        existing = repository.find_by_key(actor.id, idempotency_key)
        if existing is not None:
            rules.check_same_request(existing, new)
            return existing

    rules.check_period(starts_at, ends_at, now=new.created_at)
    resources.ensure_bookable(resource_id)

    saved = repository.add_if_free(new)
    if saved is None:
        raise ConflictError("Цей час уже зайнято")
    rules.check_same_request(saved, new)
    return saved


def cancel(booking_id: str) -> Booking:
    """Повторне скасування нічого не змінює."""
    actor = current_actor()
    booking = repository.get(booking_id)
    if booking is None:
        raise NotFoundError("Бронювання не знайдено")
    rules.check_can_cancel(booking, actor)
    if booking.status is BookingStatus.ACTIVE:
        repository.cancel(booking_id)
        booking.status = BookingStatus.CANCELLED
    return booking


def list_for_resource(resource_id: str) -> Sequence[Booking]:
    resources.ensure_exists(resource_id)
    return repository.list_active_for_resource(resource_id)


def list_mine() -> list[tuple[Booking, str]]:
    """Бронювання ініціатора разом із назвами ресурсів."""
    bookings = repository.list_for_user(current_actor().id)
    names = resources.get_names({booking.resource_id for booking in bookings})
    return [(booking, names[booking.resource_id]) for booking in bookings]
