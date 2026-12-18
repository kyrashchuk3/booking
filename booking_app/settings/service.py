"""Робочі години. Модуль сам є WorkingHoursSource для бібліотеки booking-core."""

from datetime import time
from zoneinfo import ZoneInfo

from booking_core import WorkingHours

from booking_app.core.errors import InvalidInputError
from booking_app.settings import repository
from booking_app.users.service import require_admin


def get() -> WorkingHours:
    row = repository.get()
    days = frozenset(int(day) for day in row.days.split(",") if day)
    return WorkingHours(days=days, opens=row.opens, closes=row.closes, zone=ZoneInfo(row.zone))


def update(days: set[int], opens: time, closes: time) -> WorkingHours:
    require_admin()
    if not days or not days <= {0, 1, 2, 3, 4}:
        raise InvalidInputError("Робочі дні: від 0 (понеділок) до 4 (п'ятниця)")
    if opens >= closes:
        raise InvalidInputError("Початок робочого дня має бути раніше за кінець")
    repository.save(",".join(str(day) for day in sorted(days)), opens, closes)
    return get()
