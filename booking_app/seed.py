"""Демонстраційні користувачі: uv run python -m booking_app.seed"""

from booking_app.bookings import models as _bookings  # noqa: F401  реєструє таблицю
from booking_app.core.db import Base, SessionFactory, engine
from booking_app.resources import models as _resources  # noqa: F401  реєструє таблицю
from booking_app.users.models import Role
from booking_app.users.service import ensure_user


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionFactory() as session:
        ensure_user(session, "admin", "Адміністратор", Role.ADMIN)
        ensure_user(session, "member", "Учасник", Role.MEMBER)
    print("Готово. Користувачі для заголовка X-User-Id: admin, member")


if __name__ == "__main__":
    main()
