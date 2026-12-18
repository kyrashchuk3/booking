from dataclasses import dataclass

from sqlalchemy.orm import Session

from booking_app.core.errors import ForbiddenError, NotFoundError
from booking_app.users.models import Role, User


@dataclass(frozen=True)
class Actor:
    """Хто виконує дію. Інші модулі бачать його замість таблиці users."""

    id: str
    is_admin: bool


def get_actor(session: Session, user_id: str) -> Actor:
    user = session.get(User, user_id)
    if user is None:
        raise NotFoundError("Користувача не знайдено")
    return Actor(id=user.id, is_admin=user.role is Role.ADMIN)


def require_admin(actor: Actor) -> None:
    if not actor.is_admin:
        raise ForbiddenError("Дія доступна лише адміністратору")


def ensure_user(session: Session, user_id: str, name: str, role: Role) -> None:
    if session.get(User, user_id) is None:
        session.add(User(id=user_id, name=name, role=role))
    session.commit()
