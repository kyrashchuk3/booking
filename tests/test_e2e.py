"""E2E: справжній процес uvicorn, справжня мережа й база."""

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

import httpx2

from tests.helpers import DAY, as_user


@contextmanager
def running_server(url: str) -> Iterator[httpx2.Client]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "booking_app.main:app", "--port", str(port)],
        env=os.environ | {"DATABASE_URL": url},
    )
    try:
        with httpx2.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
            wait_until_ready(client, process)
            yield client
    finally:
        process.terminate()
        process.wait(timeout=10)


def wait_until_ready(client: httpx2.Client, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        assert process.poll() is None, "сервер зупинився під час старту"
        try:
            if client.get("/health").status_code == 200:
                return
        except httpx2.ConnectError:
            time.sleep(0.1)
    raise AssertionError("сервер не відповів за 20 секунд")


def test_booking_survives_restart(url: str) -> None:
    """Адміністратор додає ресурс, учасник бронює, сервер перезапускається."""
    period = {"starts_at": DAY.isoformat(), "ends_at": DAY.replace(hour=2).isoformat()}
    retry = as_user("member") | {"Idempotency-Key": "e2e-retry-1"}

    with running_server(url) as client:
        room = {"name": "A101", "capacity": 30}
        created = client.post("/resources", json=room, headers=as_user("admin"))
        body = {"resource_id": created.json()["id"], **period}
        first = client.post("/bookings", json=body, headers=retry)
        assert first.status_code == 202  # ніч за Києвом: заявка чекає на викладача

    with running_server(url) as client:
        mine = client.get("/bookings/mine", headers=as_user("member")).json()
        assert [item["resource_name"] for item in mine] == ["A101"]
        again = client.post("/bookings", json=body, headers=retry)
        assert again.json()["id"] == first.json()["id"]
        taken = client.post("/bookings", json=body, headers=as_user("guest"))
        assert taken.status_code == 409
