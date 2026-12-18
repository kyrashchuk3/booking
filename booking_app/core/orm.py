"""Базовий клас таблиць і спільні типи колонок."""

from enum import StrEnum

from sqlalchemy import Enum
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def text_enum(values: type[StrEnum]) -> Enum:
    """Зберігає значення текстом: нове значення не потребує ALTER TYPE."""
    return Enum(
        values,
        native_enum=False,
        length=16,
        values_callable=lambda enum: [item.value for item in enum],
    )
