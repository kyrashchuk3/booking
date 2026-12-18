# Booking: бронювання спільних ресурсів

Застосунок для бронювання аудиторій та обладнання. Головне правило: один ресурс не можна забронювати двічі на той самий час.

| Документ | Що в ньому |
| --- | --- |
| [DEFENSE-task1.md](DEFENSE-task1.md) | Захист завдання 1, точка входу для рев'ю |
| [spec.md](spec.md) | Намір і критерії прийняття |
| [docs/architecture.md](docs/architecture.md) | Модулі, ER-діаграма, зміни даних |
| [adr/](adr/) | Ключові рішення |
| [standards/](standards/) | Стандарти проєкту |
| [ai/](ai/) | Слід роботи з AI |

## Запуск

Потрібні Git і [uv](https://docs.astral.sh/uv/getting-started/installation/).

```sh
uv sync
git config core.hooksPath .githooks
uv run python -m booking_app.seed
uv run uvicorn booking_app.main:app --reload
```

Документація API: <http://127.0.0.1:8000/docs>. У заголовку `X-User-Id` вкажіть `admin` або `member`.

## Перевірки

```sh
uv run python scripts/check.py
```

Ті самі інструменти запускає git-hook: швидкий набір на коміт, повний на push. Перелік у [standards/checks.md](standards/checks.md).

## Стек

Python 3.12+, FastAPI, SQLAlchemy, SQLite, uv, Ruff, mypy, pytest, import-linter.
