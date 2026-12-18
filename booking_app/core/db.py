"""Статичні дані в пам'яті. Тимчасова заміна бази для прототипу."""

from collections import defaultdict
from threading import RLock
from typing import Any


class Database:
    def __init__(self) -> None:
        self.tables: defaultdict[str, dict[str, Any]] = defaultdict(dict)
        self.lock = RLock()

    def check(self) -> None:
        """Пам'ять доступна завжди. У базі тут буде справжній запит."""
