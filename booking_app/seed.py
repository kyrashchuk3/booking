"""Демонстраційні користувачі: uv run python -m booking_app.seed"""

from booking_app.core.db import database_url, make_engine, make_session_factory
from booking_app.schema import create_schema
from booking_app.users.models import Role
from booking_app.users.service import ensure_user


def main() -> None:
    engine = make_engine(database_url())
    create_schema(engine)
    with make_session_factory(engine)() as session:
        ensure_user(session, "admin", "Адміністратор", Role.ADMIN)
        ensure_user(session, "member", "Учасник", Role.MEMBER)
    engine.dispose()
    print("Готово. Користувачі для заголовка X-User-Id: admin, member")


if __name__ == "__main__":
    main()
