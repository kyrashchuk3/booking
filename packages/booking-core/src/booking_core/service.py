from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from booking_core import rules
from booking_core.errors import BookingConflictError, BookingNotFoundError
from booking_core.model import Actor, Booking, BookingStatus
from booking_core.ports import BookingStore, ResourceCatalog, WorkingHoursSource

DEFAULT_SCHEDULE = timedelta(days=7)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _new_id() -> str:
    return str(uuid4())


class BookingService:
    def __init__(
        self,
        store: BookingStore,
        catalog: ResourceCatalog,
        hours: WorkingHoursSource,
        now: Callable[[], datetime] = _utc_now,
        new_id: Callable[[], str] = _new_id,
    ) -> None:
        self._store = store
        self._catalog = catalog
        self._hours = hours
        self._now = now
        self._new_id = new_id

    def create(
        self,
        actor: Actor,
        resource_id: str,
        starts_at: datetime,
        ends_at: datetime,
        idempotency_key: str | None = None,
    ) -> Booking:
        new = Booking(
            id=self._new_id(),
            resource_id=resource_id,
            user_id=actor.id,
            starts_at=starts_at,
            ends_at=ends_at,
            status=BookingStatus.ACTIVE,
            created_at=self._now(),
            idempotency_key=idempotency_key,
        )
        # Повтор перевіряємо першим: він має вдатися, навіть якщо час уже минув
        # або ресурс відтоді вивели з користування.
        if idempotency_key is not None:
            existing = self._store.find_by_key(actor.id, idempotency_key)
            if existing is not None and rules.key_expired(existing, new.created_at):
                self._store.release_key(existing.id)
            elif existing is not None:
                rules.check_same_request(existing, new)
                return existing

        rules.check_period(starts_at, ends_at, now=new.created_at)
        new = replace(new, status=rules.decide_status(starts_at, ends_at, self._hours.get()))
        self._catalog.ensure_bookable(resource_id)

        saved = self._store.add_if_free(new)
        if saved is None:
            raise BookingConflictError("Цей час уже зайнято")
        rules.check_same_request(saved, new)
        return saved

    def cancel(self, actor: Actor, booking_id: str) -> Booking:
        """Повторне скасування нічого не змінює."""
        booking = self._store.get(booking_id)
        if booking is None:
            raise BookingNotFoundError("Бронювання не знайдено")
        rules.check_can_cancel(booking, actor)
        if booking.status not in (BookingStatus.ACTIVE, BookingStatus.PENDING):
            return booking
        self._store.cancel(booking_id)
        return replace(booking, status=BookingStatus.CANCELLED)

    def pending(self, actor: Actor) -> Sequence[Booking]:
        """Заявки поза робочими годинами, що чекають на рішення викладача."""
        rules.check_can_review(actor)
        return self._store.list_pending()

    def approve(self, actor: Actor, booking_id: str) -> Booking:
        return self._review(actor, booking_id, BookingStatus.ACTIVE)

    def reject(self, actor: Actor, booking_id: str) -> Booking:
        return self._review(actor, booking_id, BookingStatus.REJECTED)

    def _review(self, actor: Actor, booking_id: str, status: BookingStatus) -> Booking:
        rules.check_can_review(actor)
        booking = self._store.get(booking_id)
        if booking is None:
            raise BookingNotFoundError("Бронювання не знайдено")
        rules.check_pending(booking)
        self._store.set_status(booking_id, status)
        return replace(booking, status=status)

    def schedule(
        self,
        resource_id: str,
        period_from: datetime | None = None,
        period_to: datetime | None = None,
    ) -> Sequence[Booking]:
        """Розклад ресурсу. Без меж: найближчі 7 днів від поточного часу."""
        period_from = self._now() if period_from is None else period_from
        period_to = period_from + DEFAULT_SCHEDULE if period_to is None else period_to
        rules.check_schedule_period(period_from, period_to)
        self._catalog.ensure_exists(resource_id)
        return self._store.list_active(resource_id, period_from, period_to)

    def mine(self, actor: Actor) -> list[tuple[Booking, str]]:
        """Бронювання ініціатора разом із назвами ресурсів."""
        bookings = self._store.list_for_user(actor.id)
        names = self._catalog.get_names({booking.resource_id for booking in bookings})
        return [(booking, names[booking.resource_id]) for booking in bookings]
