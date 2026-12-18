FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS build
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md ./
COPY packages ./packages
RUN uv sync --locked --no-dev --no-install-workspace
COPY booking_app ./booking_app
RUN uv sync --locked --no-dev --no-editable

FROM python:3.13-slim-bookworm
WORKDIR /app
RUN useradd --system --no-create-home app
COPY --from=build /app/.venv /app/.venv
COPY start.sh ./
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1
USER app
EXPOSE 10000
CMD ["sh", "start.sh"]
