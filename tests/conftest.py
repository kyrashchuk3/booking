from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from booking_app.core.db import make_engine
from booking_app.core.web import get_session
from booking_app.main import app
from booking_app.schema import create_schema
from booking_app.users.models import Role
from booking_app.users.service import ensure_user


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    create_schema(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        ensure_user(session, "admin", "Адміністратор", Role.ADMIN)
        ensure_user(session, "member", "Учасник", Role.MEMBER)
        ensure_user(session, "other", "Інший учасник", Role.MEMBER)
    yield factory
    engine.dispose()


@pytest.fixture
def client(sessions: sessionmaker[Session]) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        with sessions() as session:
            yield session

    app.dependency_overrides[get_session] = override
    # Без "with": lifespan не запускається, тож робоча booking.db не створюється.
    yield TestClient(app)
    app.dependency_overrides.clear()
