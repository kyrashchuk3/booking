from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from booking_app.core.errors import ConflictError, NotFoundError
from booking_app.resources.models import Resource
from booking_app.users.service import Actor, require_admin


def list_active(session: Session) -> Sequence[Resource]:
    query = select(Resource).where(Resource.is_active).order_by(Resource.name)
    return session.scalars(query).all()


def create(session: Session, actor: Actor, name: str) -> Resource:
    require_admin(actor)
    if session.scalar(select(Resource.id).where(Resource.name == name)) is not None:
        raise ConflictError("Ресурс із такою назвою вже є")
    resource = Resource(name=name)
    session.add(resource)
    session.commit()
    return resource


def deactivate(session: Session, actor: Actor, resource_id: str) -> None:
    """Наявні бронювання лишаються, нові створити вже не можна."""
    require_admin(actor)
    resource = session.get(Resource, resource_id)
    if resource is None:
        raise NotFoundError("Ресурс не знайдено")
    resource.is_active = False
    session.commit()


def ensure_bookable(session: Session, resource_id: str) -> None:
    resource = session.get(Resource, resource_id)
    if resource is None:
        raise NotFoundError("Ресурс не знайдено")
    if not resource.is_active:
        raise ConflictError("Ресурс виведено з користування")
