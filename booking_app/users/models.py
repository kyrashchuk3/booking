from enum import StrEnum

from sqlalchemy.orm import Mapped, mapped_column

from booking_app.core.orm import Base, text_enum


class Role(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    role: Mapped[Role] = mapped_column(text_enum(Role))
