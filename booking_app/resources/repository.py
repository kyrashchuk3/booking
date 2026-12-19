import logging
from collections.abc import Sequence

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from booking_app.core.context import current_context
from booking_app.resources.models import Resource

logger = logging.getLogger(__name__)


def list_active() -> Sequence[Resource]:
    query = select(Resource).where(Resource.is_active).order_by(Resource.name)
    found = current_context().db.run("resources.list_active", lambda s: s.scalars(query).all())
    logger.info("resources.list_active: рядків %d", len(found))
    return found


def get(resource_id: str) -> Resource | None:
    resource = current_context().db.run("resources.get", lambda s: s.get(Resource, resource_id))
    logger.info("resources.get: %s", "знайдено" if resource else "немає")
    return resource


def get_many(resource_ids: set[str]) -> Sequence[Resource]:
    query = select(Resource).where(Resource.id.in_(resource_ids))
    found = current_context().db.run("resources.get_many", lambda s: s.scalars(query).all())
    logger.info("resources.get_many: рядків %d", len(found))
    return found


def add_if_name_free(resource: Resource) -> bool:
    try:
        current_context().db.run("resources.add", lambda session: session.add(resource))
    except IntegrityError:  # єдине обмеження, яке тут можна порушити, це унікальна назва
        logger.info("resources.add_if_name_free: назва зайнята")
        return False
    logger.info("resources.add_if_name_free: додано")
    return True


def set_active(resource_id: str, active: bool) -> bool:
    query = (
        update(Resource)
        .where(Resource.id == resource_id)
        .values(is_active=active)
        .returning(Resource.id)
    )
    changed = current_context().db.run("resources.set_active", lambda s: s.scalar(query))
    logger.info("resources.set_active(%s): %s", active, "змінено" if changed else "немає")
    return changed is not None
