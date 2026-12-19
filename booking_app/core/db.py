"""PostgreSQL: пул, транзакції, повтори, журнал запитів і переклад збоїв."""

import logging
import os
import time
from collections.abc import Callable
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import DBAPIError, IntegrityError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm import Session

from booking_app.core.context import current_stats
from booking_app.core.errors import StorageUnavailableError

logger = logging.getLogger(__name__)

# 127.0.0.1, а не localhost: на Windows localhost спершу пробує IPv6 (::1),
# а Docker слухає лише IPv4, тож кожне нове з'єднання чекало ~2 с.
LOCAL_URL = "postgresql://booking:booking@127.0.0.1:55432/booking"
ATTEMPTS = 3
# Серіалізація та взаємне блокування: база вже відкотила транзакцію, повтор безпечний.
RETRYABLE = {"40001", "40P01"}

# Текст зі spec-task2.md: тимчасова технічна проблема і пропозиція спробувати пізніше.
UNAVAILABLE = "Тимчасова технічна проблема: база даних недоступна. Спробуйте пізніше."


def database_url() -> str:
    return os.getenv("DATABASE_URL", LOCAL_URL)


def driver_url(url: str) -> str:
    """Хостинг дає postgresql://, а SQLAlchemy треба назвати драйвер."""
    scheme, _, rest = url.partition("://")
    return f"postgresql+psycopg://{rest}" if scheme in ("postgres", "postgresql") else url


def sqlstate(error: DBAPIError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


class Database:
    def __init__(self, url: str) -> None:
        self.engine = create_engine(
            driver_url(url),
            # Без overflow: зайві з'єднання закривалися б і відкривалися на кожному запиті.
            pool_size=10,
            max_overflow=0,
            pool_timeout=5,
            pool_pre_ping=True,
            connect_args={
                "connect_timeout": 3,
                "options": "-c statement_timeout=5000 -c lock_timeout=2000 -c timezone=UTC",
            },
        )
        _log_queries(self.engine)

    def check(self) -> None:
        self.run("db.check", lambda session: session.execute(text("SELECT now()")))

    def run[T](self, name: str, operation: Callable[[Session], T]) -> T:
        """Виконує операцію в одній транзакції. Єдине місце, де транзакції починаються."""
        for attempt in range(1, ATTEMPTS + 1):
            try:
                with Session(self.engine, expire_on_commit=False) as session, session.begin():
                    result = operation(session)
                logger.info("%s: транзакцію завершено", name)
                return result
            except IntegrityError:
                logger.info("%s: відкочено, порушено обмеження", name)
                raise  # репозиторій знає, що означає його обмеження
            except (OperationalError, InterfaceError, PoolTimeoutError) as error:
                state = sqlstate(error) if isinstance(error, DBAPIError) else None
                logger.warning("%s: збій бази, спроба %d, код %s", name, attempt, state)
                if state not in RETRYABLE or attempt == ATTEMPTS:
                    raise StorageUnavailableError(UNAVAILABLE) from error
                time.sleep(0.05 * attempt)
        raise AssertionError("недосяжно")

    def close(self) -> None:
        self.engine.dispose()


def _log_queries(engine: Any) -> None:  # noqa: ANN401  події SQLAlchemy не типізовані
    @event.listens_for(engine, "before_cursor_execute")
    def _before(
        _connection: Any,  # noqa: ANN401
        _cursor: Any,  # noqa: ANN401
        _statement: str,
        _parameters: Any,  # noqa: ANN401
        context: Any,  # noqa: ANN401
        _many: bool,
    ) -> None:
        context.booking_started = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def _after(
        _connection: Any,  # noqa: ANN401
        cursor: Any,  # noqa: ANN401
        statement: str,
        _parameters: Any,  # noqa: ANN401
        context: Any,  # noqa: ANN401
        _many: bool,
    ) -> None:
        duration = (time.perf_counter() - context.booking_started) * 1000
        stats = current_stats()
        if stats is not None:
            stats.queries += 1
            stats.db_ms += duration
        # Параметри не пишемо: там можуть бути особисті дані.
        short = " ".join(statement.split())[:120]
        logger.info("sql %s | рядків %s, %.1f мс", short, cursor.rowcount, duration)

    @event.listens_for(engine, "handle_error")
    def _error(context: Any) -> None:  # noqa: ANN401
        logger.warning("sql помилка: %s", type(context.original_exception).__name__)
