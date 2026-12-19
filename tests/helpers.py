from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from httpx2 import Response

_WEEK_AHEAD = (datetime.now(UTC) + timedelta(days=7)).replace(
    hour=0, minute=0, second=0, microsecond=0
)
# Четвер: типовий робочий день. 10:00–12:00 UTC це 12:00–15:00 за Києвом, усередині робочих годин.
DAY = _WEEK_AHEAD + timedelta(days=(3 - _WEEK_AHEAD.weekday()) % 7)


def as_user(user: str) -> dict[str, str]:
    return {"X-User-Id": user}


def add_resource(client: TestClient, user: str = "admin", name: str = "Проєктор") -> Response:
    body = {"name": name, "capacity": 30, "features": ["проєктор"]}
    return client.post("/resources", json=body, headers=as_user(user))


def book(
    client: TestClient,
    resource_id: str,
    start: int,
    end: int,
    user: str = "member",
    key: str | None = None,
) -> Response:
    body = {
        "resource_id": resource_id,
        "starts_at": (DAY + timedelta(hours=start)).isoformat(),
        "ends_at": (DAY + timedelta(hours=end)).isoformat(),
    }
    headers = as_user(user) | ({"Idempotency-Key": key} if key else {})
    return client.post("/bookings", json=body, headers=headers)


def cancel(client: TestClient, booking_id: str, user: str) -> Response:
    return client.post(f"/bookings/{booking_id}/cancel", headers=as_user(user))
