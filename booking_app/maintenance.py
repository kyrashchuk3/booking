"""Довгі операції з базою після старту: uv run python -m booking_app.maintenance

Індекси будуються через CONCURRENTLY, тому запис у таблицю не зупиняється.
Команду можна запускати скільки завгодно разів.
"""

import logging

from sqlalchemy import create_engine, text

from booking_app.core.context import Context, use_context
from booking_app.core.db import Database, database_url, driver_url
from booking_app.core.logs import setup_logging

logger = logging.getLogger("booking_app.maintenance")  # __name__ тут був би __main__

LOCK_ID = 7_340_002

INDEXES = {
    # Розклад ресурсу за часом: діапазонний індекс обмеження не вміє сортувати.
    "ix_bookings_schedule": (
        "CREATE INDEX CONCURRENTLY ix_bookings_schedule"
        " ON bookings (resource_id, starts_at) WHERE status = 'active'"
    ),
    # Заявки на розгляд викладача: без індексу база перебирала всю таблицю (Seq Scan).
    # Частковий індекс містить лише заявки, що чекають, і вже впорядкований за часом.
    "ix_bookings_pending": (
        "CREATE INDEX CONCURRENTLY ix_bookings_pending"
        " ON bookings (starts_at) WHERE status = 'pending'"
    ),
}

IS_VALID = text("SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass(:name)")


def build_indexes(url: str) -> None:
    engine = create_engine(driver_url(url), isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        lock = {"id": LOCK_ID}
        if not connection.scalar(text("SELECT pg_try_advisory_lock(:id)"), lock):
            logger.info("індекси вже будує інший контейнер")
            return
        for name, statement in INDEXES.items():
            valid = connection.scalar(IS_VALID, {"name": name})
            if valid:
                logger.info("індекс %s готовий", name)
                continue
            if valid is False:  # залишок перерваної побудови
                connection.execute(text(f"DROP INDEX CONCURRENTLY {name}"))
            connection.execute(text(statement))
            logger.info("індекс %s створено", name)
        connection.scalar(text("SELECT pg_advisory_unlock(:id)"), lock)
    engine.dispose()


if __name__ == "__main__":
    setup_logging()
    with use_context(Context(process_id="maintenance", db=Database(database_url()))):
        build_indexes(database_url())
