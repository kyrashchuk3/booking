from datetime import time

from booking_core import WorkingHours
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from booking_app.settings import service
from booking_app.users.dependencies import authenticate

router = APIRouter(prefix="/settings", tags=["settings"], dependencies=[Depends(authenticate)])


class WorkingHoursIO(BaseModel):
    days: set[int] = Field(description="0 — понеділок … 4 — п'ятниця")
    opens: time
    closes: time
    zone: str = "Europe/Kyiv"


def to_output(hours: WorkingHours) -> WorkingHoursIO:
    return WorkingHoursIO(
        days=set(hours.days), opens=hours.opens, closes=hours.closes, zone=str(hours.zone)
    )


@router.get("/working-hours")
def get_working_hours() -> WorkingHoursIO:
    return to_output(service.get())


@router.put("/working-hours")
def update_working_hours(data: WorkingHoursIO) -> WorkingHoursIO:
    return to_output(service.update(data.days, data.opens, data.closes))
