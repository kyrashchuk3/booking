"""Навантаження справжнього сервера на окремій базі з реалістичним обсягом даних.

Запуск через scripts/dev.py: load, profile, explain.
"""

import asyncio
import json
import os
import platform
import random
import re
import socket
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx2
import psutil
from sqlalchemy import create_engine, make_url, text

from booking_app.bookings.repository import pending_query, schedule_query, user_query
from booking_app.core.db import LOCAL_URL, driver_url
from booking_app.maintenance import build_indexes
from booking_app.migrate import migrate

REPORTS = Path(__file__).resolve().parent.parent / "reports"
USERS, RESOURCES, SLOTS = 2_000, 200, 1_000  # 200 тисяч бронювань
WORKERS, WARMUP, DURATION, REPEATS = 10, 3, 15, 3

# Частка кожної дії в типовій роботі сервісу. Частки обрав студент (ai/08-task5-rework.md):
# основний користувач — викладач, студенти частіше дивляться, ніж бронюють.
MIX = {
    "розклад ресурсу": 10,
    "мої бронювання": 15,
    "створення": 25,
    "список ресурсів": 10,
    "заявки на розгляд": 35,
    "підтвердити або відхилити": 5,
}
TEACHER = "teacher"

FILL = """
INSERT INTO users SELECT 'u' || n, 'Користувач ' || n, 'member'
  FROM generate_series(0, :users - 1) n;
INSERT INTO users VALUES ('teacher', 'Викладач', 'admin');
INSERT INTO resources SELECT 'r' || n, 'Ресурс ' || n, true, 30, '{}'
  FROM generate_series(0, :resources - 1) n;
INSERT INTO bookings (id, resource_id, user_id, starts_at, ends_at, status, created_at)
  SELECT gen_random_uuid()::text, 'r' || r, 'u' || ((r * 7919 + s) % :users),
         day + s * interval '1 hour', day + (s + 1) * interval '1 hour',
         CASE WHEN s % 10 = 0 THEN 'cancelled' WHEN s % 100 = 5 THEN 'pending'
              ELSE 'active' END, now()
  FROM generate_series(0, :resources - 1) r, generate_series(0, :slots - 1) s,
       (SELECT date_trunc('hour', now()) - interval '700 hours' AS day) base;
"""


@contextmanager
def filled_database() -> Iterator[str]:
    server = make_url(driver_url(os.getenv("TEST_DATABASE_URL", LOCAL_URL)))
    name = f"load_{uuid4().hex}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    url = server.set(database=name).render_as_string(hide_password=False)
    try:
        migrate(url)
        engine = create_engine(url, isolation_level="AUTOCOMMIT")
        sizes = {"users": USERS, "resources": RESOURCES, "slots": SLOTS}
        with engine.connect() as connection:
            for statement in FILL.split(";\n"):
                if statement.strip():
                    used = {key: value for key, value in sizes.items() if f":{key}" in statement}
                    connection.execute(text(statement), used)
        build_indexes(url)
        with engine.connect() as connection:
            connection.execute(text("VACUUM ANALYZE"))
        engine.dispose()
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
        admin.dispose()


@contextmanager
def server(url: str, log: Path) -> Iterator[tuple[str, psutil.Process]]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [sys.executable, "-m", "uvicorn", "booking_app.main:app", "--no-access-log"]
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(
            [*command, "--port", str(port)],
            env=os.environ | {"DATABASE_URL": url, "PYTHONUTF8": "1", "GIT_SHA": current_sha()},
            stdout=output,
            stderr=output,
        )
        try:
            base = f"http://127.0.0.1:{port}"
            deadline = time.monotonic() + 20
            while True:
                if process.poll() is not None or time.monotonic() > deadline:
                    raise SystemExit(f"Сервер не запустився, див. {log}")
                try:
                    if httpx2.get(f"{base}/health", trust_env=False).status_code == 200:
                        break
                except httpx2.ConnectError:
                    time.sleep(0.1)
            yield base, server_process(process.pid)
        finally:
            process.terminate()
            process.wait(timeout=15)


def server_process(pid: int) -> psutil.Process:
    """На Windows python.exe з .venv лише запускає справжній інтерпретатор дочірнім процесом.

    Без цього CPU і RAM міряються для обгортки й виходять близькими до нуля.
    """
    launcher = psutil.Process(pid)
    children = launcher.children(recursive=True)
    return max(children, key=lambda child: child.memory_info().rss) if children else launcher


def current_sha() -> str:
    result = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True)
    return result.stdout.strip() or "local"


def pending_ids(url: str) -> list[str]:
    engine = create_engine(url)
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT id FROM bookings WHERE status = 'pending'"))
        ids = [row[0] for row in rows]
    engine.dispose()
    return ids


PENDING: list[str] = []


async def one_action(client: httpx2.AsyncClient, name: str, dice: random.Random) -> int:
    headers = {"X-User-Id": f"u{dice.randrange(USERS)}"}
    resource = f"r{dice.randrange(RESOURCES)}"
    if name == "заявки на розгляд":
        reply = await client.get("/bookings/pending", headers={"X-User-Id": TEACHER})
    elif name == "підтвердити або відхилити":
        # Заявку, яку вже розглянули, сервер чесно відхиляє з 409.
        action = dice.choice(["approve", "reject"])
        url = f"/bookings/{dice.choice(PENDING)}/{action}"
        reply = await client.post(url, headers={"X-User-Id": TEACHER})
    elif name == "розклад ресурсу":
        reply = await client.get("/bookings", params={"resource_id": resource}, headers=headers)
    elif name == "мої бронювання":
        reply = await client.get("/bookings/mine", headers=headers)
    elif name == "список ресурсів":
        reply = await client.get("/resources", headers=headers)
    else:
        # Після заповненого періоду. Частина запитів збігається і чесно отримує 409.
        start = datetime.now(UTC) + timedelta(hours=1_000 + dice.randrange(20_000))
        body = {
            "resource_id": resource,
            "starts_at": start.isoformat(),
            "ends_at": (start + timedelta(minutes=30)).isoformat(),
        }
        headers["Idempotency-Key"] = str(uuid4())
        reply = await client.post("/bookings", json=body, headers=headers)
    return reply.status_code


async def load(base: str, seconds: float, seed: int) -> tuple[dict[str, list[float]], int]:
    """Кожен працівник надсилає наступний запит одразу після відповіді."""
    times: dict[str, list[float]] = defaultdict(list)
    failures = 0
    stop = time.perf_counter() + seconds

    async def worker(client: httpx2.AsyncClient, dice: random.Random) -> None:
        nonlocal failures
        while time.perf_counter() < stop:
            name = dice.choices(list(MIX), weights=list(MIX.values()))[0]
            started = time.perf_counter()
            status = await one_action(client, name, dice)
            times[name].append((time.perf_counter() - started) * 1000)
            # 202 — заявка поза робочими годинами чекає на викладача, це не помилка;
            # 422 — вихідні: генератор вибирає час навмання, і це очікувана відмова
            failures += status not in (200, 201, 202, 409, 422)

    async with httpx2.AsyncClient(base_url=base, trust_env=False, timeout=30) as client:
        await asyncio.gather(
            *(worker(client, random.Random(seed * 1000 + n)) for n in range(WORKERS))
        )
    return times, failures


def percentiles(values: list[float]) -> dict[str, float]:
    cuts = statistics.quantiles(values, n=100, method="inclusive")
    return {"p50": cuts[49], "p95": cuts[94], "p99": cuts[98]}


def database_share(log: Path) -> tuple[float, float]:
    """Середній час запиту та його частина, проведена в базі, з логів застосунку."""
    text_ = log.read_text(encoding="utf-8")
    pairs = re.findall(r"відповідь \d+ за ([\d.]+) мс, база ([\d.]+) мс", text_)
    total = [float(a) for a, _ in pairs]
    database = [float(b) for _, b in pairs]
    return statistics.mean(total), statistics.mean(database)


def run_load() -> None:
    runs = []
    log = REPORTS / "server.log"
    with filled_database() as url, server(url, log) as (base, process):
        PENDING[:] = pending_ids(url)
        version = httpx2.get(f"{base}/version", trust_env=False).json()["sha"]
        asyncio.run(load(base, WARMUP, seed=0))
        for repeat in range(1, REPEATS + 1):
            cpu_before, started = process.cpu_times(), time.perf_counter()
            times, failures = asyncio.run(load(base, DURATION, seed=repeat))
            wall = time.perf_counter() - started
            cpu = process.cpu_times()
            used = cpu.user + cpu.system - cpu_before.user - cpu_before.system
            everything = [value for values in times.values() for value in values]
            runs.append(
                {
                    "rps": len(everything) / wall,
                    "failures": failures,
                    "cpu_percent": 100 * used / wall,
                    "rss_mb": process.memory_info().rss / 2**20,
                    "усі запити": percentiles(everything),
                    **{name: percentiles(times[name]) for name in MIX},
                }
            )
            print(f"повтор {repeat}: {json.dumps(runs[-1], ensure_ascii=False)}", flush=True)
    total, database = database_share(log)
    report = {
        "version": version,
        "machine": f"{platform.system()}, CPU {os.cpu_count()}, Python {platform.python_version()}",
        "workers": WORKERS,
        "seconds": DURATION,
        "server_ms": total,
        "database_ms": database,
        "runs": runs,
    }
    (REPORTS / "load.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print_report(report)


def print_report(report: dict[str, object]) -> None:
    runs = report["runs"]
    assert isinstance(runs, list)

    def cell(values: list[float]) -> str:
        return f"{statistics.median(values):.1f} ({min(values):.1f}–{max(values):.1f})"

    print(
        f"\nВерсія {report['version']}; {report['machine']}; медіана (мін–макс) {REPEATS} повторів"
    )
    print("\n| Дія | p50, мс | p95, мс | p99, мс |\n| --- | --- | --- | --- |")
    for name in ("усі запити", *MIX):
        cells = [cell([run[name][key] for run in runs]) for key in ("p50", "p95", "p99")]
        print(f"| {name} | {' | '.join(cells)} |")
    print(f"\nЗапитів за секунду: {cell([run['rps'] for run in runs])}")
    print(f"CPU сервера, % одного ядра: {cell([run['cpu_percent'] for run in runs])}")
    print(f"RAM, МБ: {cell([run['rss_mb'] for run in runs])}")
    print(f"Помилок: {sum(run['failures'] for run in runs)}")
    print(
        f"Середній запит на сервері {report['server_ms']:.1f} мс,"
        f" база {report['database_ms']:.1f} мс"
    )


def run_profile() -> None:
    raw = REPORTS / "profile.txt"
    py_spy = Path(sys.executable).with_name("py-spy.exe" if os.name == "nt" else "py-spy")
    with filled_database() as url, server(url, REPORTS / "server.log") as (base, process):
        PENDING[:] = pending_ids(url)
        asyncio.run(load(base, WARMUP, seed=0))
        command = [
            str(py_spy),
            "record",
            "--gil",
            "--pid",
            str(process.pid),
            "--duration",
            str(DURATION),
        ]
        profiler = subprocess.Popen([*command, "--format", "raw", "--output", str(raw)])
        asyncio.run(load(base, DURATION + 2, seed=1))
        if profiler.wait(timeout=60) != 0:
            raise SystemExit("py-spy не зміг під'єднатися: на macOS потрібен sudo")
    print_profile(raw)


# Від вузького до широкого: перший збіг на стеку визначає, на що пішов час.
AREAS = {
    "логування": ("logging/__init__.py", "core/logs.py"),
    "SQLAlchemy і драйвер": ("sqlalchemy", "psycopg"),
    "перевірка та JSON (pydantic, FastAPI)": ("pydantic", "fastapi", "json/"),
    "сервер і маршрути (uvicorn, Starlette)": ("uvicorn", "starlette", "h11", "httptools"),
}


def print_profile(raw: Path) -> None:
    samples: dict[str, int] = defaultdict(int)
    for line in raw.read_text(encoding="utf-8").splitlines():
        stack, _, count = line.rpartition(" ")
        frames = stack.split(";")[::-1]
        area = next(
            (
                name
                for frame in frames
                for name, marks in AREAS.items()
                if any(mark in frame for mark in marks)
            ),
            "інше",
        )
        samples[area] += int(count)
    total = sum(samples.values())
    print("\n| Куди йде час CPU | Частка |\n| --- | --- |")
    for area, hits in sorted(samples.items(), key=lambda item: -item[1]):
        print(f"| {area} | {100 * hits / total:.0f}% |")
    print(f"\nПовний профіль: {raw}")


def run_explain() -> None:
    now = datetime.now(UTC)
    queries = {
        "розклад ресурсу за 7 днів": schedule_query("r7", now, now + timedelta(days=7)),
        "мої бронювання": user_query("u7"),
        "заявки на розгляд": pending_query(),
    }
    with filled_database() as url:
        engine = create_engine(url)
        with engine.connect() as connection:
            for table in ("users", "resources", "bookings"):
                count = connection.scalar(text(f"SELECT count(*) FROM {table}"))
                print(f"{table}: {count} рядків")
            for name, query in queries.items():
                compiled = query.compile(engine, compile_kwargs={"literal_binds": True})
                print(f"\n{name}")
                plan = connection.exec_driver_sql(f"EXPLAIN (ANALYZE, BUFFERS) {compiled}")
                print("\n".join(row[0] for row in plan))
        engine.dispose()


if __name__ == "__main__":
    REPORTS.mkdir(exist_ok=True)
    {"load": run_load, "profile": run_profile, "explain": run_explain}[sys.argv[1]]()
