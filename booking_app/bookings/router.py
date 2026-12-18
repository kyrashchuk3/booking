from collections.abc import Sequence

from fastapi import APIRouter
from pydantic import AwareDatetime, BaseModel, ConfigDict

from booking_app.bookings import service
from booking_app.bookings.models import Booking, BookingStatus
from booking_app.core.web import SessionDep
from booking_app.users.dependencies import ActorDep

router = APIRouter(prefix="/bookings", tags=["bookings"])


class BookingIn(BaseModel):
    resource_id: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    resource_id: str
    user_id: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    status: BookingStatus


@router.get("", response_model=list[BookingOut])
def list_bookings(resource_id: str, session: SessionDep, actor: ActorDep) -> Sequence[Booking]:
    return service.list_for_resource(session, resource_id)


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(data: BookingIn, session: SessionDep, actor: ActorDep) -> Booking:
    return service.create(session, actor, data.resource_id, data.starts_at, data.ends_at)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: str, session: SessionDep, actor: ActorDep) -> Booking:
    return service.cancel(session, actor, booking_id)
