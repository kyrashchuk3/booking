import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text

from booking_app.core.db import LOCAL_URL, driver_url
from booking_app.main import create_app
from booking_app.maintenance import build_indexes
from booking_app.migrate import migrate
from booking_app.seed import seed


@pytest.fixture(scope="session")
def migrated_url() -> Iterator[str]:
    """Окрема база на кожен прогін: паралельні запуски не заважають одне одному."""
    server = make_url(driver_url(os.getenv("TEST_DATABASE_URL", LOCAL_URL)))
    name = f"test_{uuid4().hex}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = server.set(database=name).render_as_string(hide_password=False)
    try:
        migrate(url)
        build_indexes(url)
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


@pytest.fixture
def url(migrated_url: str) -> str:
    """Порожня база з трьома користувачами."""
    engine = create_engine(migrated_url)
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE bookings, resources, users"))
        reset = "UPDATE working_hours SET days = '3,4', opens = '10:00', closes = '16:00'"
        connection.execute(text(reset))
    engine.dispose()
    seed(migrated_url)
    return migrated_url


@pytest.fixture
def client(url: str) -> Iterator[TestClient]:
    with TestClient(create_app(url)) as client:
        yield client
