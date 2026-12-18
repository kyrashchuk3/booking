# Booking: бронювання спільних ресурсів

Застосунок для бронювання аудиторій та обладнання. Головне правило: один ресурс не можна забронювати двічі на той самий час.

## Захист

| Документ | Завдання |
| --- | --- |
| [DEFENSE-task1.md](DEFENSE-task1.md) | Завдання 1: фундамент |

## Документи

| Документ | Що в ньому |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | Модулі, рівні, ER-діаграма |
| [docs/api.md](docs/api.md) | Сценарії та помилки API |
| [adr/](adr/) | Ключові рішення |
| [standards/](standards/) | Стандарти проєкту |
| [ai/](ai/) | Слід роботи з AI |

## Запуск

Потрібен [uv](https://docs.astral.sh/uv/getting-started/installation/) і Git.

```sh
uv sync
git config core.hooksPath .githooks
uv run uvicorn booking_app.main:app --reload --no-access-log
```

Документація API: <http://127.0.0.1:8000/docs>. У заголовку `X-User-Id` вкажіть `admin`, `member` або `guest`.

## Команди

| Команда | Що робить |
| --- | --- |
| `uv run python scripts/check.py` | Усі перевірки, як у git-hook |

Команди однакові для Windows, macOS і Linux, тому окремого Makefile немає.

## Стек

Python 3.12+, FastAPI, SQLAlchemy, uv, Ruff, mypy, pytest, import-linter.
