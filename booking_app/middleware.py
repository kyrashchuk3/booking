"""Створює контекст на кожен запит і обробляє всі помилки в одному місці."""

import logging
import re
from time import perf_counter
from uuid import uuid4

from booking_core import (
    BookingConflictError,
    BookingForbiddenError,
    BookingNotFoundError,
    InvalidBookingError,
)
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from booking_app.core.context import Context, use_context
from booking_app.core.errors import (
    ConflictError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
    StorageUnavailableError,
    UnauthorizedError,
)

logger = logging.getLogger(__name__)

PROCESS_HEADER = "X-Process-Id"
# Чужий ID потрапляє в логи, тому дозволяємо лише безпечні символи.
VALID_PROCESS_ID = re.compile(r"[A-Za-z0-9_-]{8,64}")

STATUS_CODES: dict[type[Exception], int] = {
    InvalidInputError: 422,
    UnauthorizedError: 401,
    ForbiddenError: 403,
    NotFoundError: 404,
    ConflictError: 409,
    StorageUnavailableError: 503,
    InvalidBookingError: 422,
    BookingForbiddenError: 403,
    BookingNotFoundError: 404,
    BookingConflictError: 409,
}


def error_response(error: Exception, process_id: str) -> JSONResponse:
    """Єдиний глобальний обробник помилок."""
    status = STATUS_CODES.get(type(error), 500)
    if type(error) in STATUS_CODES:
        detail = str(error)
        logger.warning("помилка %s: %s", type(error).__name__, detail)
    else:
        detail = "Внутрішня помилка"  # подробиці лише в лозі
        logger.error("неочікувана помилка", exc_info=error)
    response = JSONResponse({"detail": detail, "process_id": process_id}, status_code=status)
    if status == 503:
        response.headers["Retry-After"] = "1"
    return response


class ProcessMiddleware:
    """Чистий ASGI: BaseHTTPMiddleware губить contextvars між задачами."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        given = Headers(scope=scope).get(PROCESS_HEADER, "")
        process_id = given if VALID_PROCESS_ID.fullmatch(given) else str(uuid4())
        status = 0

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[PROCESS_HEADER] = process_id
            await send(message)

        context = Context(process_id=process_id, db=scope["app"].state.db)
        with use_context(context):
            started = perf_counter()
            logger.info("запит %s %s", scope["method"], scope["path"])
            try:
                await self.app(scope, receive, send_with_id)
            except Exception as error:
                if status:  # відповідь уже почала надсилатися, замінити її не можна
                    raise
                await error_response(error, process_id)(scope, receive, send_with_id)
            finally:
                duration = (perf_counter() - started) * 1000
                logger.info(
                    "відповідь %s за %.1f мс, база %.1f мс, запитів %d",
                    status,
                    duration,
                    context.stats.db_ms,
                    context.stats.queries,
                )
