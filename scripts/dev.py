"""Команди розробника, однакові для Windows, macOS і Linux.

uv run python scripts/dev.py db      піднімає локальну базу
uv run python scripts/dev.py setup   база + міграції + демонстраційні користувачі
uv run python scripts/dev.py test    база + усі тести + покриття гілок
uv run python scripts/dev.py mutation   мутаційне тестування бібліотеки booking_core
uv run python scripts/dev.py load       навантаження: p50/p95/p99, CPU, RAM
uv run python scripts/dev.py profile    куди йде час CPU під навантаженням
uv run python scripts/dev.py explain    плани ключових запитів до бази
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*command: str) -> None:
    print("$", " ".join(command), flush=True)
    code = subprocess.run(command, cwd=ROOT).returncode
    if code != 0:
        sys.exit(code)


def python(*args: str) -> None:
    run(sys.executable, *args)


def start_database() -> None:
    # У CI базу дає середовище, тоді Docker тут не потрібен.
    if "TEST_DATABASE_URL" not in os.environ:
        run("docker", "compose", "up", "--detach", "--wait", "db")


def db() -> None:
    start_database()


def setup() -> None:
    start_database()
    python("-m", "booking_app.migrate")
    python("-m", "booking_app.seed")
    python("-m", "booking_app.maintenance")


def test() -> None:
    start_database()
    python(
        "-m",
        "pytest",
        "-q",
        "--cov=booking_app",
        "--cov=booking_core",
        "--cov-branch",
        "--cov-fail-under=90",
    )


def mutation() -> None:
    """Не переривайте: інструмент тимчасово змінює файли й повертає їх у кінці."""
    start_database()
    reports = ROOT / "reports"
    shutil.rmtree(reports, ignore_errors=True)
    reports.mkdir()
    for name in ("rules", "service"):
        # Голе "python" у test-command на Windows знаходить системний Python без pytest:
        # підпроцес шукає його поруч зі справжнім python.exe, а не у venv.
        # Тому підставляємо шлях до інтерпретатора, яким запущено цей скрипт.
        text = (ROOT / "mutation" / f"{name}.toml").read_text(encoding="utf-8")
        interpreter = Path(sys.executable).as_posix()
        config = reports / f"{name}.toml"
        config.write_text(text.replace('"python ', f"\"'{interpreter}' "), encoding="utf-8")
        session = f"reports/{name}.sqlite"
        run("cosmic-ray", "baseline", str(config))  # на червоних тестах звіт не має сенсу
        run("cosmic-ray", "init", str(config), session)
        run("cosmic-ray", "exec", str(config), session)
        run("cr-report", session, "--surviving-only", "--show-diff")


def measure() -> None:
    start_database()
    python("-m", "scripts.load", sys.argv[1])


COMMANDS = {
    "db": db,
    "setup": setup,
    "test": test,
    "mutation": mutation,
    "load": measure,
    "profile": measure,
    "explain": measure,
}


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]]()


if __name__ == "__main__":
    main()
