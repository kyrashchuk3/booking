"""Сценарії через HTTP. Однакові для статичних даних і для бази."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from tests.helpers import add_resource, as_user, book, cancel


@pytest.mark.smoke
def test_create_conflict_cancel_rebook(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    resource_id = add_resource(client).json()["id"]
    first = book(client, resource_id, 10, 12)
    assert first.status_code == 201
    assert book(client, resource_id, 11, 13, user="guest").status_code == 409
    assert cancel(client, first.json()["id"], "member").json()["status"] == "cancelled"
    assert book(client, resource_id, 11, 13, user="guest").status_code == 201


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


def test_simultaneous_retries_return_one_booking(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    with ThreadPoolExecutor(8) as pool:
        replies = list(
            pool.map(lambda _: book(client, resource_id, 10, 12, key="retry-001"), range(8))
        )
    assert {reply.status_code for reply in replies} == {201}
    assert len({reply.json()["id"] for reply in replies}) == 1


def test_key_cannot_be_reused_for_another_request(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    assert book(client, resource_id, 10, 12, key="retry-001").status_code == 201
    assert book(client, resource_id, 14, 15, key="retry-001").status_code == 409
    assert book(client, resource_id, 14, 15, user="guest", key="retry-001").status_code == 201


def test_retry_succeeds_after_resource_deactivated(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    first = book(client, resource_id, 10, 12, key="retry-001")
    client.delete(f"/resources/{resource_id}", headers=as_user("admin"))
    assert book(client, resource_id, 10, 12, key="retry-001").json() == first.json()


def test_permissions(client: TestClient) -> None:
    assert client.get("/resources").status_code == 401
    assert client.get("/resources", headers=as_user("nobody")).status_code == 401
    assert add_resource(client, user="member").status_code == 403
    resource_id = add_resource(client).json()["id"]
    booking_id = book(client, resource_id, 10, 12).json()["id"]
    assert cancel(client, booking_id, "guest").status_code == 403
    assert cancel(client, booking_id, "admin").status_code == 200
    assert cancel(client, booking_id, "admin").status_code == 200


def test_invalid_input(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    assert book(client, resource_id, 12, 10).status_code == 422
    assert book(client, resource_id, -24 * 30, 10).status_code == 422
    assert book(client, "missing", 10, 12).status_code == 404
    assert cancel(client, "missing", "member").status_code == 404
    assert add_resource(client).status_code == 409
    assert add_resource(client, name="").status_code == 422


def test_deactivated_resource_keeps_bookings(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    book(client, resource_id, 10, 12)
    url = f"/resources/{resource_id}"
    assert client.delete(url, headers=as_user("admin")).status_code == 204
    assert book(client, resource_id, 14, 15).status_code == 409
    assert client.get("/resources", headers=as_user("member")).json() == []
    listed = client.get("/bookings", params={"resource_id": resource_id}, headers=as_user("guest"))
    assert len(listed.json()) == 1


def test_my_bookings_have_resource_names(client: TestClient) -> None:
    for name in ("A101", "A102"):
        book(client, add_resource(client, name=name).json()["id"], 10, 12)
    mine = client.get("/bookings/mine", headers=as_user("member")).json()
    assert {item["resource_name"] for item in mine} == {"A101", "A102"}
    assert client.get("/bookings/mine", headers=as_user("guest")).json() == []
