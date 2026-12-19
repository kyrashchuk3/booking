from collections.abc import Sequence
from uuid import uuid4

from booking_app.core.errors import ConflictError, NotFoundError
from booking_app.resources import repository
from booking_app.resources.models import Resource
from booking_app.users.service import require_admin


def list_active() -> Sequence[Resource]:
    return repository.list_active()


def create(name: str, capacity: int, features: list[str]) -> Resource:
    require_admin()
    resource = Resource(
        id=str(uuid4()), name=name, is_active=True, capacity=capacity, features=features
    )
    if not repository.add_if_name_free(resource):
        raise ConflictError("Ресурс із такою назвою вже є")
    return resource


def deactivate(resource_id: str) -> None:
    """Наявні бронювання лишаються, нові створити вже не можна."""
    require_admin()
    if not repository.set_active(resource_id, False):
        raise NotFoundError("Ресурс не знайдено")


def activate(resource_id: str) -> None:
    """Викладач знову відкриває закриту аудиторію для бронювань."""
    require_admin()
    if not repository.set_active(resource_id, True):
        raise NotFoundError("Ресурс не знайдено")


def _get(resource_id: str) -> Resource:
    resource = repository.get(resource_id)
    if resource is None:
        raise NotFoundError("Ресурс не знайдено")
    return resource


def ensure_exists(resource_id: str) -> None:
    _get(resource_id)


def ensure_bookable(resource_id: str) -> None:
    if not _get(resource_id).is_active:
        raise ConflictError("Ресурс виведено з користування")


def get_names(resource_ids: set[str]) -> dict[str, str]:
    """Усі назви одним запитом, щоб список бронювань не робив запит на кожен рядок."""
    return {resource.id: resource.name for resource in repository.get_many(resource_ids)}
