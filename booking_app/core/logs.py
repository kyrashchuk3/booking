"""Логер, який сам додає ID бізнес-процесу до кожного рядка."""

import logging

from booking_app.core.context import current_process_id

_default_factory = logging.getLogRecordFactory()


def _record_with_process_id(*args: object, **kwargs: object) -> logging.LogRecord:
    record = _default_factory(*args, **kwargs)
    record.process_id = current_process_id()
    return record


def setup_logging() -> None:
    logging.setLogRecordFactory(_record_with_process_id)
    logger = logging.getLogger("booking_app")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s process=%(process_id)s %(message)s")
        )
        logger.addHandler(handler)
