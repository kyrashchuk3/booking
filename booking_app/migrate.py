"""Міграції структури: uv run python -m booking_app.migrate"""

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from booking_app.core.db import database_url, driver_url

LOCK_ID = 7_340_001


def migrate(url: str) -> None:
    engine = create_engine(
        driver_url(url),
        # Краще швидко впасти, ніж тримати чергу запитів старої версії.
        connect_args={"options": "-c lock_timeout=5000"},
    )
    config = Config()
    config.set_main_option("script_location", "booking_app:migrations")
    with engine.begin() as connection:
        # Два контейнери можуть стартувати разом: другий чекає, поки завершить перший.
        connection.execute(text("SET LOCAL lock_timeout = '60s'"))
        connection.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": LOCK_ID})
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    engine.dispose()


if __name__ == "__main__":
    migrate(database_url())
    print("Міграції застосовано")
