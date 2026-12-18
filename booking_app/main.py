"""Збирає модулі в один застосунок і перекладає помилки у HTTP."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from booking_app.bookings.router import router as bookings_router
from booking_app.core.db import database_url, make_engine, make_session_factory
from booking_app.core.errors import (
    ConflictError,
    DomainError,
    ForbiddenError,
    InvalidInputError,
    NotFoundError,
)
from booking_app.resources.router import router as resources_router
from booking_app.schema import create_schema

STATUS_CODES: dict[type[DomainError], int] = {
    NotFoundError: 404,
    ForbiddenError: 403,
    ConflictError: 409,
    InvalidInputError: 422,
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = make_engine(database_url())
    create_schema(engine)
    app.state.sessions = make_session_factory(engine)
    yield
    engine.dispose()


app = FastAPI(title="Booking", lifespan=lifespan)
app.include_router(resources_router)
app.include_router(bookings_router)


@app.exception_handler(DomainError)
async def handle_domain_error(_request: Request, error: DomainError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=STATUS_CODES.get(type(error), 400))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
