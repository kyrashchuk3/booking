"""Єдина точка запуску перевірок для людини та git-hook.

uv run python scripts/check.py            усі перевірки робочої папки
uv run python scripts/check.py --staged   те, що піде в коміт (pre-commit)
uv run python scripts/check.py --head     останній коміт (pre-push)
"""

import io
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

QUICK = [
    ("формат", ["ruff", "format", "--check", "."]),
    ("лінтер", ["ruff", "check", "."]),
    ("типи", ["mypy"]),
    ("межі модулів", ["lint-imports"]),
]
SMOKE = [("smoke-тест", ["pytest", "-q", "-m", "smoke"])]
FULL = [
    ("усі тести", [sys.executable, "scripts/dev.py", "test"]),
    ("збірка", ["uv", "build", "--all-packages", "--out-dir", "dist"]),
]


def run(steps: list[tuple[str, list[str]]], folder: Path) -> int:
    # Git передає hook-ам свої GIT_* змінні; у тимчасовій копії вони зайві.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["PYTHONUTF8"] = "1"
    # Інакше бібліотека імпортувалася б із робочої папки, а не з перевіреної копії.
    env["PYTHONPATH"] = str(folder / "packages" / "booking-core" / "src")
    for name, command in steps:
        print(f"-> {name}", flush=True)
        if subprocess.run(command, cwd=folder, env=env).returncode != 0:
            print(f"\nЗУПИНЕНО: не пройдено перевірку «{name}»", file=sys.stderr)
            return 1
    print("Усі перевірки пройдено")
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("", "--staged", "--head"):
        print(__doc__)
        return 2
    if not mode:
        return run(QUICK + FULL, ROOT)

    # Перевіряємо саме вміст git, а не робочу папку: інакше незакомічене
    # виправлення приховало б помилку в самому коміті.
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name).resolve()
        if mode == "--staged":
            prefix = f"--prefix={folder.as_posix()}/"
            subprocess.run(["git", "checkout-index", "--all", prefix], cwd=ROOT, check=True)
            return run(QUICK + SMOKE, folder)
        archive = subprocess.run(
            ["git", "archive", "HEAD"], cwd=ROOT, check=True, stdout=subprocess.PIPE
        ).stdout
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(folder, filter="data")
        return run(QUICK + FULL, folder)


if __name__ == "__main__":
    sys.exit(main())
