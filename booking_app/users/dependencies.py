from typing import Annotated

from fastapi import Depends, Header

from booking_app.core.web import SessionDep
from booking_app.users import service


def current_actor(session: SessionDep, x_user_id: Annotated[str, Header()]) -> service.Actor:
    """Тимчасова заміна входу: довіряємо заголовку X-User-Id. Не для продакшену."""
    return service.get_actor(session, x_user_id)


ActorDep = Annotated[service.Actor, Depends(current_actor)]
