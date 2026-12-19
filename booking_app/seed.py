"""Демонстраційні користувачі, окремо від міграцій: uv run python -m booking_app.seed"""

from booking_app.core.context import Context, use_context
from booking_app.core.db import Database, database_url
from booking_app.core.logs import setup_logging
from booking_app.users.service import ensure_demo_users
import os

def seed(url: str) -> None:
    db = Database(url)
    with use_context(Context(process_id="seed", db=db)):
        ensure_demo_users()
    db.close()


if __name__ == "__main__":
    setup_logging()
    seed(database_url())
    print("Готово. Користувачі для заголовка X-User-Id: admin, member, guest")
