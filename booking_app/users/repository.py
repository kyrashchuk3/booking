import logging

from booking_app.core.context import current_context
from booking_app.users.models import User

logger = logging.getLogger(__name__)


def get(user_id: str) -> User | None:
    user: User | None = current_context().db.tables["users"].get(user_id)
    logger.info("users.get: %s", "знайдено" if user else "немає")
    return user


def add_missing(users: list[User]) -> None:
    db = current_context().db
    with db.lock:
        for user in users:
            db.tables["users"].setdefault(user.id, user)
    logger.info("users.add_missing: перевірено %d", len(users))
