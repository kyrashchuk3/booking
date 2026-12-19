from sqlalchemy import ARRAY, String
from sqlalchemy.orm import Mapped, mapped_column

from booking_app.core.orm import Base


class Resource(Base):
    __tablename__ = "resources"

    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    is_active: Mapped[bool]
    capacity: Mapped[int]
    features: Mapped[list[str]] = mapped_column(ARRAY(String))
