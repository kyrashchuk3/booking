import logging

from sqlalchemy.dialects.postgresql import insert

from booking_app.core.context import current_context
from booking_app.users.models import User

logger = logging.getLogger(__name__)


def get(user_id: str) -> User | None:
    user = current_context().db.run("users.get", lambda session: session.get(User, user_id))
    logger.info("users.get: %s", "знайдено" if user else "немає")
    return user


def add_missing(users: list[User]) -> None:
    rows = [{"id": user.id, "name": user.name, "role": user.role} for user in users]
    query = insert(User).on_conflict_do_nothing()
    current_context().db.run("users.add_missing", lambda session: session.execute(query, rows))
    logger.info("users.add_missing: перевірено %d", len(users))
