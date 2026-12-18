"""Усі таблиці застосунку в одному місці.

Зовнішні ключі між таблицями import-linter не бачить, тому залежність
від усіх моделей записано тут явно, а не прихованими імпортами.
"""

from sqlalchemy import Engine

from booking_app.bookings.models import Booking
from booking_app.core.db import Base
from booking_app.resources.models import Resource
from booking_app.users.models import User

# Імпорт моделі додає її таблицю до Base.metadata. Нова модель має з'явитися тут.
MODELS = (User, Resource, Booking)


def create_schema(engine: Engine) -> None:
    Base.metadata.create_all(engine)
