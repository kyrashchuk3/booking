from datetime import time

from sqlalchemy.orm import Mapped, mapped_column

from booking_app.core.orm import Base


class WorkingHoursRow(Base):
    """Один рядок: робочі години для всіх ресурсів."""

    __tablename__ = "working_hours"

    id: Mapped[int] = mapped_column(primary_key=True)
    days: Mapped[str]  # номери днів через кому, 0 — понеділок
    opens: Mapped[time]
    closes: Mapped[time]
    zone: Mapped[str]
