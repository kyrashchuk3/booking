from collections.abc import Sequence

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from booking_app.resources import service
from booking_app.resources.models import Resource
from booking_app.users.dependencies import authenticate

router = APIRouter(prefix="/resources", tags=["resources"], dependencies=[Depends(authenticate)])


class ResourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    capacity: int = Field(gt=0, le=1000)
    features: list[str] = Field(default_factory=list, max_length=20)


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    is_active: bool
    capacity: int
    features: list[str]


@router.get("", response_model=list[ResourceOut])
def list_resources() -> Sequence[Resource]:
    return service.list_active()


@router.post("", response_model=ResourceOut, status_code=201)
def create_resource(data: ResourceIn) -> Resource:
    return service.create(data.name, data.capacity, data.features)


@router.delete("/{resource_id}", status_code=204)
def deactivate_resource(resource_id: str) -> None:
    service.deactivate(resource_id)


@router.post("/{resource_id}/activate", status_code=204)
def activate_resource(resource_id: str) -> None:
    service.activate(resource_id)
