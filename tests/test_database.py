"""Те, чого не видно на статичних даних: збої, повтори, N+1, схема."""

import logging
from typing import Any

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from booking_app.core.db import UNAVAILABLE, Database
from booking_app.core.errors import StorageUnavailableError
from booking_app.core.orm import Base
from booking_app.main import create_app
from booking_app.migrate import migrate
from tests.helpers import add_resource, as_user, book

DEAD_URL = "postgresql://booking:booking@localhost:1/booking"


def test_start_fails_without_database() -> None:
    with pytest.raises(StorageUnavailableError), TestClient(create_app(DEAD_URL)):
        pass


def test_database_failure_returns_503(client: TestClient) -> None:
    app: Any = client.app
    app.state.db = Database(DEAD_URL)
    reply = client.get("/resources", headers=as_user("member"))
    assert reply.status_code == 503
    assert reply.headers["Retry-After"] == "1"
    assert "localhost" not in reply.text
    # Розбіжність 3 з audit-task2.md: користувач бачить, що спробувати треба пізніше.
    assert reply.json()["detail"] == UNAVAILABLE


def test_locked_row_returns_503_and_later_succeeds(client: TestClient, url: str) -> None:
    resource_id = add_resource(client).json()["id"]
    engine = create_engine(url)
    with engine.begin() as other:
        other.execute(text("LOCK TABLE resources IN ACCESS EXCLUSIVE MODE"))
        assert book(client, resource_id, 10, 12, key="retry-001").status_code == 503
    engine.dispose()
    assert book(client, resource_id, 10, 12, key="retry-001").status_code == 201


class FakeDeadlock(Exception):
    sqlstate = "40P01"


@pytest.mark.parametrize(("failures", "succeeds"), [(2, True), (3, False)])
def test_deadlock_is_retried_three_times(url: str, failures: int, succeeds: bool) -> None:
    calls = 0

    def operation(_session: Session) -> str:
        nonlocal calls
        calls += 1
        if calls <= failures:
            raise OperationalError("UPDATE", {}, FakeDeadlock())
        return "ok"

    db = Database(url)
    if succeeds:
        assert db.run("test", operation) == "ok"
    else:
        with pytest.raises(StorageUnavailableError):
            db.run("test", operation)
    assert calls == 3
    db.close()


def test_my_bookings_do_not_query_per_row(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    for number in range(10):
        book(client, add_resource(client, name=f"A{number}").json()["id"], 10, 12)
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="booking_app"):
        assert len(client.get("/bookings/mine", headers=as_user("member")).json()) == 10
    queries = [r for r in caplog.records if r.getMessage().startswith("sql ")]
    assert len(queries) == 3  # користувач, бронювання, назви


def test_migrations_match_models(migrated_url: str) -> None:
    engine = create_engine(migrated_url)
    with engine.connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []
    engine.dispose()


def test_migrations_can_run_twice(migrated_url: str) -> None:
    migrate(migrated_url)
