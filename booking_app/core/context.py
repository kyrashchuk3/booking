"""Контекст бізнес-процесу: ID, база та ініціатор без передавання параметрами."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from booking_app.core.db import Database


@dataclass(frozen=True)
class Actor:
    """Хто виконує дію."""

    id: str
    is_admin: bool


@dataclass
class QueryStats:
    """Скільки запитів до бази зробив процес: так видно N+1 і час очікування."""

    queries: int = 0
    db_ms: float = 0.0


@dataclass
class Context:
    process_id: str
    db: "Database"
    actor: Actor | None = None
    stats: QueryStats = field(default_factory=QueryStats)


_current: ContextVar[Context | None] = ContextVar("booking_context", default=None)


@contextmanager
def use_context(context: Context) -> Iterator[Context]:
    token = _current.set(context)
    try:
        yield context
    finally:
        _current.reset(token)


def current_context() -> Context:
    context = _current.get()
    if context is None:
        raise RuntimeError("Код викликано поза бізнес-процесом")
    return context


def current_actor() -> Actor:
    actor = current_context().actor
    if actor is None:
        raise RuntimeError("Ініціатора не визначено: роут не захищено authenticate")
    return actor


def current_process_id() -> str:
    """Для логера: поза бізнес-процесом повертає риску, а не помилку."""
    context = _current.get()
    return "-" if context is None else context.process_id


def current_stats() -> QueryStats | None:
    context = _current.get()
    return None if context is None else context.stats
