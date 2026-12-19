"""Сценарії через HTTP. Однакові для статичних даних і для бази."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.helpers import DAY, add_resource, as_user, book, cancel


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
    # 14:00 UTC — після робочих годин за Києвом, тому заявка на розгляд
    assert book(client, resource_id, 14, 15, user="guest", key="retry-001").status_code == 202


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
    period = {"period_from": DAY.isoformat(), "period_to": (DAY + timedelta(days=1)).isoformat()}
    params = {"resource_id": resource_id, **period}
    listed = client.get("/bookings", params=params, headers=as_user("guest"))
    assert len(listed.json()) == 1


def test_schedule_shows_only_requested_period(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    book(client, resource_id, 10, 12)
    book(client, resource_id, 12, 13)

    def starts(period_from: int, period_to: int) -> list[str]:
        params = {
            "resource_id": resource_id,
            "period_from": (DAY + timedelta(hours=period_from)).isoformat(),
            "period_to": (DAY + timedelta(hours=period_to)).isoformat(),
        }
        reply = client.get("/bookings", params=params, headers=as_user("guest"))
        return [item["starts_at"][11:13] for item in reply.json()]

    assert starts(0, 24) == ["10", "12"]
    assert starts(11, 12) == ["10"]  # почалося раніше, але ще триває
    assert starts(13, 14) == []


def test_my_bookings_have_resource_names(client: TestClient) -> None:
    for name in ("A101", "A102"):
        book(client, add_resource(client, name=name).json()["id"], 10, 12)
    mine = client.get("/bookings/mine", headers=as_user("member")).json()
    assert {item["resource_name"] for item in mine} == {"A101", "A102"}
    assert client.get("/bookings/mine", headers=as_user("guest")).json() == []


def test_weekend_and_working_hours(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    active = book(client, resource_id, 10, 12)
    assert (active.status_code, active.json()["status"]) == (201, "active")
    pending = book(client, resource_id, 14, 15)  # 16:00+ за Києвом
    assert (pending.status_code, pending.json()["status"]) == (202, "pending")
    assert book(client, resource_id, 14, 15, user="guest").status_code == 409
    saturday = book(client, resource_id, 24 * 2 + 10, 24 * 2 + 11)
    assert saturday.status_code == 422
    assert "вихідні" in saturday.json()["detail"]


def test_teacher_approves_and_rejects(client: TestClient) -> None:
    resource_id = add_resource(client).json()["id"]
    first = book(client, resource_id, 14, 15).json()["id"]
    second = book(client, resource_id, 15, 16, user="guest").json()["id"]
    assert client.get("/bookings/pending", headers=as_user("member")).status_code == 403
    assert client.post(f"/bookings/{first}/approve", headers=as_user("member")).status_code == 403
    pending = client.get("/bookings/pending", headers=as_user("admin")).json()
    assert [item["id"] for item in pending] == [first, second]
    approved = client.post(f"/bookings/{first}/approve", headers=as_user("admin"))
    assert approved.json()["status"] == "active"
    rejected = client.post(f"/bookings/{second}/reject", headers=as_user("admin"))
    assert rejected.json()["status"] == "rejected"
    again = client.post(f"/bookings/{second}/approve", headers=as_user("admin"))
    assert again.status_code == 409
    assert book(client, resource_id, 15, 16).json()["status"] == "pending"


def test_teacher_changes_working_hours(client: TestClient) -> None:
    url = "/settings/working-hours"
    assert client.get(url, headers=as_user("member")).json() == {
        "days": [3, 4],
        "opens": "10:00:00",
        "closes": "16:00:00",
        "zone": "Europe/Kyiv",
    }
    wide = {"days": [0, 1, 2, 3, 4], "opens": "08:00:00", "closes": "20:00:00"}
    assert client.put(url, json=wide, headers=as_user("member")).status_code == 403
    assert client.put(url, json=wide, headers=as_user("admin")).status_code == 200
    resource_id = add_resource(client).json()["id"]
    assert book(client, resource_id, 14, 15).json()["status"] == "active"  # тепер до 20:00
    weekend = {"days": [5], "opens": "08:00:00", "closes": "20:00:00"}
    assert client.put(url, json=weekend, headers=as_user("admin")).status_code == 422
    backwards = {"days": [3], "opens": "16:00:00", "closes": "10:00:00"}
    assert client.put(url, json=backwards, headers=as_user("admin")).status_code == 422


def test_expired_key_creates_new_booking(client: TestClient, url: str) -> None:
    from sqlalchemy import create_engine, text

    resource_id = add_resource(client).json()["id"]
    first = book(client, resource_id, 10, 11, key="retry-001").json()
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("UPDATE bookings SET created_at = now() - interval '25 hours'"))
    engine.dispose()
    second = book(client, resource_id, 11, 12, key="retry-001")
    assert second.status_code == 201
    assert second.json()["id"] != first["id"]


def test_room_has_capacity_and_features(client: TestClient) -> None:
    """Розбіжність 1 з audit-task2.md: студент бачить місткість і характеристики."""
    add_resource(client)
    rooms = client.get("/resources", headers=as_user("member")).json()
    assert rooms[0]["capacity"] == 30
    assert rooms[0]["features"] == ["проєктор"]
    without = client.post("/resources", json={"name": "Б-2"}, headers=as_user("admin"))
    assert without.status_code == 422
    zero = {"name": "Б-2", "capacity": 0}
    assert client.post("/resources", json=zero, headers=as_user("admin")).status_code == 422


def test_teacher_reopens_room(client: TestClient) -> None:
    """Розбіжність 2 з audit-task2.md: закриту аудиторію можна знову відкрити."""
    resource_id = add_resource(client).json()["id"]
    url = f"/resources/{resource_id}"
    client.delete(url, headers=as_user("admin"))
    assert book(client, resource_id, 10, 11).status_code == 409
    assert client.post(f"{url}/activate", headers=as_user("member")).status_code == 403
    assert client.post(f"{url}/activate", headers=as_user("admin")).status_code == 204
    assert book(client, resource_id, 10, 11).status_code == 201
    missing = client.post("/resources/nope/activate", headers=as_user("admin"))
    assert missing.status_code == 404
