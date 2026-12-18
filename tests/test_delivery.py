"""Те, на що спирається деплой: версія, міграції, індекси, формат комітів."""

import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from booking_app.maintenance import build_indexes

COMMIT_CHECK = [sys.executable, "scripts/check_commits.py", "--file"]


def test_version_is_commit_sha(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RENDER_GIT_COMMIT", "abc123")
    assert client.get("/version").json() == {"sha": "abc123"}


def test_missing_index_is_built_and_second_run_is_harmless(migrated_url: str) -> None:
    engine = create_engine(migrated_url)
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX ix_bookings_schedule"))
    build_indexes(migrated_url)
    build_indexes(migrated_url)
    with engine.connect() as connection:
        query = text("SELECT indisvalid FROM pg_index WHERE indexrelid = to_regclass(:name)")
        assert connection.scalar(query, {"name": "ix_bookings_schedule"}) is True
    engine.dispose()


@pytest.mark.parametrize(
    ("message", "accepted"),
    [
        ("feat: add booking limit", True),
        ("fix(bookings)!: reject past time", True),
        ("Merge branch 'main' into task4", True),
        ("updated stuff", False),
        ("feat:missing space", False),
        ("", False),
    ],
)
def test_commit_format(tmp_path: Path, message: str, accepted: bool) -> None:
    file = tmp_path / "message"
    file.write_text(message + "\n", encoding="utf-8")
    assert (subprocess.run([*COMMIT_CHECK, str(file)]).returncode == 0) is accepted
