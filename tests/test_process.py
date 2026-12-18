"""ID бізнес-процесу, логи та глобальний обробник помилок."""

import logging

import pytest
from fastapi.testclient import TestClient

from booking_app.resources import service
from tests.helpers import add_resource, as_user, book


def test_every_log_line_has_process_id(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    resource_id = add_resource(client).json()["id"]
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="booking_app"):
        reply = book(client, resource_id, 10, 12)
    ids = {getattr(r, "process_id", None) for r in caplog.records if r.name.startswith("booking")}
    assert ids == {reply.headers["X-Process-Id"]}
    assert "bookings.add_if_free: додано" in caplog.text


def test_client_process_id_is_kept_only_if_safe(client: TestClient) -> None:
    good = client.get("/health", headers={"X-Process-Id": "process-42"})
    assert good.headers["X-Process-Id"] == "process-42"
    bad = client.get("/health", headers={"X-Process-Id": "bad id; level=ERROR"})
    assert bad.headers["X-Process-Id"] != "bad id; level=ERROR"


def test_unexpected_error_hides_details(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken() -> None:
        raise RuntimeError("секретна подробиця")

    monkeypatch.setattr(service, "list_active", broken)
    reply = client.get("/resources", headers=as_user("member"))
    assert reply.status_code == 500
    assert reply.json() == {
        "detail": "Внутрішня помилка",
        "process_id": reply.headers["X-Process-Id"],
    }
