from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from pydantic import AwareDatetime, BaseModel, ConfigDict

from booking_app.bookings import service
from booking_app.bookings.models import Booking, BookingStatus
from booking_app.users.dependencies import authenticate

router = APIRouter(prefix="/bookings", tags=["bookings"], dependencies=[Depends(authenticate)])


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


class MyBookingOut(BaseModel):
    booking: BookingOut
    resource_name: str


@router.get("", response_model=list[BookingOut])
def list_bookings(resource_id: str) -> Sequence[Booking]:
    return service.list_for_resource(resource_id)


@router.get("/mine")
def list_my_bookings() -> list[MyBookingOut]:
    return [
        MyBookingOut(booking=BookingOut.model_validate(booking), resource_name=name)
        for booking, name in service.list_mine()
    ]


@router.post("", response_model=BookingOut, status_code=201)
def create_booking(
    data: BookingIn,
    idempotency_key: Annotated[str | None, Header(min_length=8, max_length=64)] = None,
) -> Booking:
    return service.create(data.resource_id, data.starts_at, data.ends_at, idempotency_key)


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: str) -> Booking:
    return service.cancel(booking_id)
