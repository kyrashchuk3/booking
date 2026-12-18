import logging
from collections.abc import Sequence

from booking_app.core.context import current_context
from booking_app.resources.models import Resource

logger = logging.getLogger(__name__)


def list_active() -> Sequence[Resource]:
    rows: list[Resource] = list(current_context().db.tables["resources"].values())
    found = sorted((row for row in rows if row.is_active), key=lambda row: row.name)
    logger.info("resources.list_active: рядків %d", len(found))
    return found


def get(resource_id: str) -> Resource | None:
    resource: Resource | None = current_context().db.tables["resources"].get(resource_id)
    logger.info("resources.get: %s", "знайдено" if resource else "немає")
    return resource


def add_if_name_free(resource: Resource) -> bool:
    db = current_context().db
    with db.lock:
        added = all(row.name != resource.name for row in db.tables["resources"].values())
        if added:
            db.tables["resources"][resource.id] = resource
    logger.info("resources.add_if_name_free: %s", "додано" if added else "назва зайнята")
    return added


def deactivate(resource_id: str) -> bool:
    db = current_context().db
    with db.lock:
        resource = db.tables["resources"].get(resource_id)
        if resource is not None:
            resource.is_active = False
    logger.info("resources.deactivate: %s", "змінено" if resource else "немає")
    return resource is not None
