from typing import Annotated

from fastapi import Header

from booking_app.core.context import current_context
from booking_app.users import service


def authenticate(x_user_id: Annotated[str | None, Header()] = None) -> None:
    """Тимчасова заміна входу: довіряємо заголовку X-User-Id. Не для продакшену."""
    current_context().actor = service.identify(x_user_id)
