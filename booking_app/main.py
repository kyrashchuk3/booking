"""Збирає модулі в один застосунок і готує ресурси на старті."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from booking_core import BookingService
from fastapi import FastAPI

from booking_app.bookings.repository import SqlBookingStore
from booking_app.bookings.router import router as bookings_router
from booking_app.core.context import Context, current_context, use_context
from booking_app.core.db import Database, database_url
from booking_app.core.logs import setup_logging
from booking_app.middleware import ProcessMiddleware
from booking_app.resources import service as resources
from booking_app.resources.router import router as resources_router
from booking_app.settings import service as working_hours
from booking_app.settings.router import router as settings_router


def create_app(url: str | None = None) -> FastAPI:
    setup_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(url or database_url())
        with use_context(Context(process_id="startup", db=db)):
            db.check()  # база недоступна: краще впасти зараз, ніж на першому запиті
        app.state.db = db
        yield
        db.close()

    app = FastAPI(title="Booking", lifespan=lifespan)
    # Єдине місце, де бібліотека отримує реалізації своїх залежностей.
    app.state.bookings = BookingService(
        store=SqlBookingStore(), catalog=resources, hours=working_hours
    )
    app.add_middleware(ProcessMiddleware)
    app.include_router(resources_router)
    app.include_router(bookings_router)
    app.include_router(settings_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        current_context().db.check()
        return {"status": "ok"}

    @app.get("/version")
    def version() -> dict[str, str]:
        # Render сам передає SHA коміту, з якого зібрано образ.
        return {"sha": os.getenv("RENDER_GIT_COMMIT") or os.getenv("GIT_SHA") or "local"}

    return app


app = create_app()
