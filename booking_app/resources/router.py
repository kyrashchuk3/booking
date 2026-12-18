from collections.abc import Sequence

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from booking_app.core.web import SessionDep
from booking_app.resources import service
from booking_app.resources.models import Resource
from booking_app.users.dependencies import ActorDep

router = APIRouter(prefix="/resources", tags=["resources"])


class ResourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    is_active: bool


@router.get("", response_model=list[ResourceOut])
def list_resources(session: SessionDep) -> Sequence[Resource]:
    return service.list_active(session)


@router.post("", response_model=ResourceOut, status_code=201)
def create_resource(data: ResourceIn, session: SessionDep, actor: ActorDep) -> Resource:
    return service.create(session, actor, data.name)


@router.delete("/{resource_id}", status_code=204)
def deactivate_resource(resource_id: str, session: SessionDep, actor: ActorDep) -> None:
    service.deactivate(session, actor, resource_id)
