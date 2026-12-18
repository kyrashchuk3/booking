from booking_core import Actor

from booking_app.core.context import current_actor
from booking_app.core.errors import ForbiddenError, UnauthorizedError
from booking_app.users import repository
from booking_app.users.models import Role, User


def identify(user_id: str | None) -> Actor:
    user = repository.get(user_id) if user_id else None
    if user is None:
        raise UnauthorizedError("Невідомий користувач")
    return Actor(id=user.id, is_admin=user.role is Role.ADMIN)


def require_admin() -> None:
    if not current_actor().is_admin:
        raise ForbiddenError("Дія доступна лише адміністратору")


def ensure_demo_users() -> None:
    """Реєстрації ще немає, тому користувачів додає окрема команда seed."""
    repository.add_missing(
        [
            User(id="admin", name="Адміністратор", role=Role.ADMIN),
            User(id="member", name="Учасник", role=Role.MEMBER),
            User(id="guest", name="Гість", role=Role.MEMBER),
        ]
    )
