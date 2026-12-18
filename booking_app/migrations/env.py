"""Alembic отримує готове з'єднання від booking_app.migrate."""

from alembic import context

from booking_app.bookings import models as _bookings  # noqa: F401  реєструє таблицю
from booking_app.core.orm import Base
from booking_app.resources import models as _resources  # noqa: F401  реєструє таблицю
from booking_app.settings import models as _settings  # noqa: F401  реєструє таблицю
from booking_app.users import models as _users  # noqa: F401  реєструє таблицю

context.configure(connection=context.config.attributes["connection"], target_metadata=Base.metadata)
with context.begin_transaction():
    context.run_migrations()
