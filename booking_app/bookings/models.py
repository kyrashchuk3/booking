from datetime import datetime

from booking_core import BookingStatus
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from booking_app.core.orm import Base, text_enum


class BookingRow(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("starts_at < ends_at", name="booking_period_valid"),
        # Накладку забороняє сама база, тому одночасні запити її не створять.
        ExcludeConstraint(
            ("resource_id", "="),
            (text("tstzrange(starts_at, ends_at)"), "&&"),
            where=text("status IN ('active', 'pending')"),
            using="gist",
            name="booking_no_overlap",
        ),
        Index(
            "ix_bookings_schedule",
            "resource_id",
            "starts_at",
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "ix_bookings_pending",
            "starts_at",
            postgresql_where=text("status = 'pending'"),
        ),
        UniqueConstraint("user_id", "idempotency_key", name="booking_idempotency"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[BookingStatus] = mapped_column(text_enum(BookingStatus))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str | None]
