from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

DAY = (datetime.now(UTC) + timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)


def add_resource(client: TestClient, user: str = "admin", name: str = "Проєктор") -> Response:
    return client.post("/resources", json={"name": name}, headers={"X-User-Id": user})


def book(
    client: TestClient, resource_id: str, start: int, end: int, user: str = "member"
) -> Response:
    body = {
        "resource_id": resource_id,
        "starts_at": (DAY + timedelta(hours=start)).isoformat(),
        "ends_at": (DAY + timedelta(hours=end)).isoformat(),
    }
    return client.post("/bookings", json=body, headers={"X-User-Id": user})


def cancel(client: TestClient, booking_id: str, user: str) -> Response:
    return client.post(f"/bookings/{booking_id}/cancel", headers={"X-User-Id": user})


@pytest.mark.smoke
def test_create_conflict_cancel_rebook(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    resource_id = add_resource(client).json()["id"]
    first = book(client, resource_id, 10, 12)
    assert first.status_code == 201
    assert book(client, resource_id, 11, 13, user="other").status_code == 409
    assert cancel(client, first.json()["id"], "member").json()["status"] == "cancelled"
    assert book(client, resource_id, 11, 13, user="other").status_code == 201


@pytest.mark.parametrize(
    ("start", "end", "status"),
    [(8, 10, 201), (12, 14, 201), (9, 11, 409), (11, 13, 409), (10, 11, 409), (9, 13, 409)],
)
def test_overlap_boundaries(client: TestClient, start: int, end: int, status: int) -> None:
    resource_id = add_resource(client).json()["id"]
    book(client, resource_id, 10, 12)
    assert book(client, resource_id, start, end).status_code == status


def test_simultaneous_requests_create_one_booking(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: book(client, resource_id, 10, 12).status_code, range(8)))
    assert sorted(codes) == [201] + [409] * 7


def test_permissions(client: TestClient) -> None:
    assert add_resource(client, user="member").status_code == 403
    resource_id = add_resource(client).json()["id"]
    booking_id = book(client, resource_id, 10, 12).json()["id"]
    assert cancel(client, booking_id, "other").status_code == 403
    assert cancel(client, booking_id, "admin").status_code == 200


def test_invalid_period(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    assert book(client, resource_id, 12, 10).status_code == 422
    assert book(client, resource_id, -24 * 30, 10).status_code == 422


def test_deactivated_resource_keeps_bookings(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    book(client, resource_id, 10, 12)
    headers = {"X-User-Id": "admin"}
    assert client.delete(f"/resources/{resource_id}", headers=headers).status_code == 204
    assert book(client, resource_id, 14, 15).status_code == 409
    listed = client.get("/bookings", params={"resource_id": resource_id}, headers=headers)
    assert len(listed.json()) == 1


def test_schema_lists_every_table() -> None:
    from booking_app.core.db import Base
    from booking_app.schema import MODELS

    assert {model.__tablename__ for model in MODELS} == set(Base.metadata.tables)


def test_importing_app_does_not_touch_database(tmp_path: Path) -> None:
    import os
    import subprocess
    import sys

    # З невідомою базою підключення падає. Імпорт має пройти, бо база ще не потрібна.
    env = os.environ | {"DATABASE_URL": "nosuchdb://nowhere"}
    code = "import booking_app.main, booking_app.seed"
    subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, check=True)
