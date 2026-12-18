from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from booking_app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client
