"""Правила бронювання: лише вхідні дані та рішення."""

from datetime import date, datetime, timedelta

from booking_core.errors import (
    BookingConflictError,
    BookingForbiddenError,
    InvalidBookingError,
)
from booking_core.model import Actor, Booking, BookingStatus, WorkingHours

MAX_SCHEDULE = timedelta(days=31)
# Ключ повтору діє добу: досить, щоб повторити запит після обриву зв'язку (spec-task2.md).
KEY_LIFETIME = timedelta(hours=25)
WEEKEND = frozenset({5, 6})
TICK = timedelta(microseconds=1)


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


def _local_days(starts_at: datetime, ends_at: datetime, hours: WorkingHours) -> list[date]:
    """Дні за місцевим часом, яких торкається бронювання. Кінець у проміжок не входить."""
    first = starts_at.astimezone(hours.zone).date()
    last = (ends_at - TICK).astimezone(hours.zone).date()
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def decide_status(starts_at: datetime, ends_at: datetime, hours: WorkingHours) -> BookingStatus:
    """У вихідні заборонено; у робочі години активне; решта йде на розгляд викладачу."""
    days = _local_days(starts_at, ends_at, hours)
    if any(day.weekday() in WEEKEND for day in days):
        raise InvalidBookingError("У вихідні бронювати не можна")
    local_start = starts_at.astimezone(hours.zone)
    local_end = ends_at.astimezone(hours.zone)
    closing = datetime.combine(local_start.date(), hours.closes, tzinfo=hours.zone)
    inside = (
        local_start.weekday() in hours.days
        and hours.opens <= local_start.time()
        and local_end <= closing
    )
    return BookingStatus.ACTIVE if inside else BookingStatus.PENDING


def check_can_review(actor: Actor) -> None:
    if not actor.is_admin:
        raise BookingForbiddenError("Розглядати заявки може лише викладач")


def check_pending(booking: Booking) -> None:
    if booking.status != BookingStatus.PENDING:
        raise BookingConflictError("Ця заявка вже не очікує розгляду")


def key_expired(saved: Booking, now: datetime) -> bool:
    """Після 24 годин ключ неактивний, і з ним можна створити нове бронювання."""
    return now - saved.created_at > KEY_LIFETIME
