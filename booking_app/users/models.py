from enum import StrEnum

from sqlalchemy.orm import Mapped, mapped_column

from booking_app.core.db import Base


class Role(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    role: Mapped[Role]
