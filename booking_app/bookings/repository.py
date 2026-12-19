"""Реалізація BookingStore для PostgreSQL."""

import logging
from collections.abc import Sequence
from dataclasses import asdict, fields
from datetime import datetime
from typing import Any

from booking_core import OCCUPYING, Booking, BookingStatus
from sqlalchemy import Select, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from booking_app.bookings.models import BookingRow
from booking_app.core.context import current_context

logger = logging.getLogger(__name__)

# Читаємо колонки, а не об'єкти ORM: вони дорожчі, а зміни ми тут не відстежуємо.
COLUMNS = [getattr(BookingRow, field.name) for field in fields(Booking)]


def schedule_query(resource_id: str, period_from: datetime, period_to: datetime) -> Select[Any]:
    period = func.tstzrange(period_from, period_to)
    return (
        select(*COLUMNS)
        .where(
            BookingRow.resource_id == resource_id,
            BookingRow.status.in_(OCCUPYING),
            func.tstzrange(BookingRow.starts_at, BookingRow.ends_at).op("&&")(period),
        )
        .order_by(BookingRow.starts_at)
    )


def user_query(user_id: str) -> Select[Any]:
    return select(*COLUMNS).where(BookingRow.user_id == user_id).order_by(BookingRow.starts_at)


def pending_query() -> Select[Any]:
    return (
        select(*COLUMNS)
        .where(BookingRow.status == BookingStatus.PENDING)
        .order_by(BookingRow.starts_at)
    )


class SqlBookingStore:
    def get(self, booking_id: str) -> Booking | None:
        return self._one("bookings.get", select(*COLUMNS).where(BookingRow.id == booking_id))

    def find_by_key(self, user_id: str, key: str) -> Booking | None:
        query = select(*COLUMNS).where(
            BookingRow.user_id == user_id, BookingRow.idempotency_key == key
        )
        return self._one("bookings.find_by_key", query)

    def add_if_free(self, new: Booking) -> Booking | None:
        query = insert(BookingRow).values(**asdict(new))
        # Одночасні вставки в одну аудиторію чекають одна одну по черзі. Без цього
        # обмеження EXCLUDE дає взаємні блокування, і на повільній машині частина
        # запитів не дочікується lock_timeout і отримує 503 замість 409.
        lock = select(func.pg_advisory_xact_lock(func.hashtext(new.resource_id)))

        def add(session: Session) -> None:
            session.execute(lock)
            session.execute(query)

        try:
            current_context().db.run("bookings.add", add)
        except IntegrityError as error:
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint not in ("booking_no_overlap", "booking_idempotency"):
                raise
            # Паралельний повтор порушує обидва обмеження, тому спершу шукаємо за ключем.
            key = new.idempotency_key
            existing = self.find_by_key(new.user_id, key) if key is not None else None
            logger.info("bookings.add_if_free: %s", "це повтор" if existing else "час зайнято")
            return existing
        logger.info("bookings.add_if_free: додано")
        return new

    def cancel(self, booking_id: str) -> None:
        query = (
            update(BookingRow)
            .where(BookingRow.id == booking_id)
            .values(status=BookingStatus.CANCELLED)
        )
        current_context().db.run("bookings.cancel", lambda session: session.execute(query))
        logger.info("bookings.cancel: змінено")

    def set_status(self, booking_id: str, status: BookingStatus) -> None:
        query = update(BookingRow).where(BookingRow.id == booking_id).values(status=status)
        current_context().db.run("bookings.set_status", lambda session: session.execute(query))
        logger.info("bookings.set_status: %s", status)

    def release_key(self, booking_id: str) -> None:
        query = update(BookingRow).where(BookingRow.id == booking_id).values(idempotency_key=None)
        current_context().db.run("bookings.release_key", lambda session: session.execute(query))
        logger.info("bookings.release_key: ключ звільнено")

    def list_pending(self) -> Sequence[Booking]:
        return self._many("bookings.list_pending", pending_query())

    def list_active(
        self, resource_id: str, period_from: datetime, period_to: datetime
    ) -> Sequence[Booking]:
        return self._many(
            "bookings.list_active", schedule_query(resource_id, period_from, period_to)
        )

    def list_for_user(self, user_id: str) -> Sequence[Booking]:
        return self._many("bookings.list_for_user", user_query(user_id))

    def _many(self, name: str, query: Select[Any]) -> list[Booking]:
        rows = current_context().db.run(name, lambda session: session.execute(query).all())
        logger.info("%s: рядків %d", name, len(rows))
        return [Booking(*row) for row in rows]

    def _one(self, name: str, query: Select[Any]) -> Booking | None:
        return next(iter(self._many(name, query)), None)
