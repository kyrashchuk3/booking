# Booking: бронювання спільних ресурсів

Застосунок для бронювання аудиторій та обладнання. Головне правило: один ресурс не можна забронювати двічі на той самий час.

## Захист

| Документ | Завдання |
| --- | --- |
| [DEFENSE-task1.md](DEFENSE-task1.md) | Завдання 1: фундамент |
| [DEFENSE-task2.md](DEFENSE-task2.md) | Завдання 2: API та база |
| [DEFENSE-task3.md](DEFENSE-task3.md) | Завдання 3: тести |
| [DEFENSE-task4.md](DEFENSE-task4.md) | Завдання 4: CI/CD |
| [DEFENSE-task5.md](DEFENSE-task5.md) | Завдання 5: продуктивність і бібліотека |

## Документи

| Документ | Що в ньому |
| --- | --- |
| [docs/architecture.md](docs/architecture.md) | Модулі, рівні, ER-діаграма |
| [docs/api.md](docs/api.md) | Сценарії та помилки API |
| [docs/testing.md](docs/testing.md) | Рівні тестів і мутаційний звіт |
| [docs/delivery.md](docs/delivery.md) | CI, політика мерджа, стейдж, міграції |
| [docs/performance.md](docs/performance.md) | Виміри до і після |
| [adr/](adr/) | Ключові рішення |
| [standards/](standards/) | Стандарти проєкту |
| [ai/](ai/) | Слід роботи з AI |

## Запуск

Потрібні [uv](https://docs.astral.sh/uv/getting-started/installation/), Git і Docker.

```sh
uv sync
git config core.hooksPath .githooks
uv run python scripts/dev.py setup
uv run uvicorn booking_app.main:app --reload --no-access-log
```

Локальна база працює на порту 55432, щоб не зачепити іншу.

Документація API: <http://127.0.0.1:8000/docs>. У заголовку `X-User-Id` вкажіть `admin`, `member` або `guest`.

## Команди

| Команда | Що робить |
| --- | --- |
| `uv run python scripts/check.py` | Усі перевірки, як у git-hook |
| `uv run python scripts/dev.py test` | База та всі тести однією командою |
| `uv run python scripts/dev.py mutation` | Мутаційне тестування |
| `uv run python scripts/dev.py load` | Навантаження: p50, p95, p99, CPU, RAM |
| `uv run python scripts/dev.py profile` | Куди йде час CPU |
| `uv run python scripts/dev.py explain` | Плани запитів до бази |

Команди однакові для Windows, macOS і Linux, тому окремого Makefile немає.

## Стек

Python 3.12+, FastAPI, SQLAlchemy, PostgreSQL, Alembic, uv, Ruff, mypy, pytest, import-linter, cosmic-ray, py-spy.
