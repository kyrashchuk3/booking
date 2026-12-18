"""Команди розробника, однакові для Windows, macOS і Linux.

uv run python scripts/dev.py db      піднімає локальну базу
uv run python scripts/dev.py setup   база + міграції + демонстраційні користувачі
uv run python scripts/dev.py test    база + усі тести
"""

import os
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


def test() -> None:
    start_database()
    python("-m", "pytest", "-q")


COMMANDS = {"db": db, "setup": setup, "test": test}


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]]()


if __name__ == "__main__":
    main()
