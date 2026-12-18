"""Що бібліотеці потрібно від застосунку. Реалізації вона не знає."""

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from booking_core.model import Booking, BookingStatus, WorkingHours


class BookingStore(Protocol):
    def get(self, booking_id: str) -> Booking | None: ...

    def find_by_key(self, user_id: str, key: str) -> Booking | None: ...

    def add_if_free(self, new: Booking) -> Booking | None:
        """Атомарно додає бронювання.

        Повертає додане або раніше створене з тим самим ключем.
        None означає, що час зайнято.
        """
        ...

    def cancel(self, booking_id: str) -> None: ...

    def set_status(self, booking_id: str, status: BookingStatus) -> None: ...

    def release_key(self, booking_id: str) -> None:
        """Забирає в бронювання прострочений ключ, щоб його можна було використати знову."""
        ...

    def list_active(
        self, resource_id: str, period_from: datetime, period_to: datetime
    ) -> Sequence[Booking]:
        """Бронювання, що займають час (активні й ті, що очікують), за часом початку."""
        ...

    def list_pending(self) -> Sequence[Booking]: ...

    def list_for_user(self, user_id: str) -> Sequence[Booking]: ...


class ResourceCatalog(Protocol):
    """Помилки каталогу бібліотека не перехоплює: їх обробляє застосунок."""

    def ensure_exists(self, resource_id: str) -> None: ...

    def ensure_bookable(self, resource_id: str) -> None: ...

    def get_names(self, resource_ids: set[str]) -> dict[str, str]: ...


class WorkingHoursSource(Protocol):
    def get(self) -> WorkingHours: ...
