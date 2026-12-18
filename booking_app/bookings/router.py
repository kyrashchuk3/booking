from collections.abc import Sequence
from typing import Annotated

from booking_core import Booking, BookingService, BookingStatus
from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict

from booking_app.core.context import current_actor
from booking_app.users.dependencies import authenticate

router = APIRouter(prefix="/bookings", tags=["bookings"], dependencies=[Depends(authenticate)])


async def get_service(request: Request) -> BookingService:
    service: BookingService = request.app.state.bookings
    return service


ServiceDep = Annotated[BookingService, Depends(get_service)]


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
def list_bookings(
    service: ServiceDep,
    resource_id: str,
    period_from: AwareDatetime | None = None,
    period_to: AwareDatetime | None = None,
) -> Sequence[Booking]:
    """Розклад ресурсу: без меж найближчі 7 днів, найбільше 31 день."""
    return service.schedule(resource_id, period_from, period_to)


@router.get("/mine")
def list_my_bookings(service: ServiceDep) -> list[MyBookingOut]:
    return [
        MyBookingOut(booking=BookingOut.model_validate(booking), resource_name=name)
        for booking, name in service.mine(current_actor())
    ]


@router.get("/pending", response_model=list[BookingOut])
def list_pending(service: ServiceDep) -> Sequence[Booking]:
    """Заявки поза робочими годинами. Лише для викладача."""
    return service.pending(current_actor())


@router.post(
    "",
    response_model=BookingOut,
    status_code=201,
    responses={202: {"model": BookingOut, "description": "Заявка поза робочими годинами"}},
)
def create_booking(
    service: ServiceDep,
    data: BookingIn,
    response: Response,
    idempotency_key: Annotated[str | None, Header(min_length=8, max_length=64)] = None,
) -> Booking:
    """201 — бронювання активне; 202 — заявка чекає на рішення викладача."""
    booking = service.create(
        current_actor(), data.resource_id, data.starts_at, data.ends_at, idempotency_key
    )
    if booking.status is BookingStatus.PENDING:
        response.status_code = 202
    return booking


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(service: ServiceDep, booking_id: str) -> Booking:
    return service.cancel(current_actor(), booking_id)


@router.post("/{booking_id}/approve", response_model=BookingOut)
def approve_booking(service: ServiceDep, booking_id: str) -> Booking:
    return service.approve(current_actor(), booking_id)


@router.post("/{booking_id}/reject", response_model=BookingOut)
def reject_booking(service: ServiceDep, booking_id: str) -> Booking:
    return service.reject(current_actor(), booking_id)
