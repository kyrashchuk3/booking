import logging

from sqlalchemy import select, update

from booking_app.core.context import current_context
from booking_app.settings.models import WorkingHoursRow

logger = logging.getLogger(__name__)


def get() -> WorkingHoursRow:
    query = select(WorkingHoursRow).where(WorkingHoursRow.id == 1)
    row = current_context().db.run("settings.get", lambda session: session.scalars(query).one())
    logger.info("settings.get: прочитано")
    return row


def save(days: str, opens: object, closes: object) -> None:
    query = (
        update(WorkingHoursRow)
        .where(WorkingHoursRow.id == 1)
        .values(days=days, opens=opens, closes=closes)
    )
    current_context().db.run("settings.save", lambda session: session.execute(query))
    logger.info("settings.save: змінено")
