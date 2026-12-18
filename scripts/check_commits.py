"""Перевіряє повідомлення комітів за Conventional Commits. Працює без залежностей.

python scripts/check_commits.py origin/main..HEAD   усі коміти діапазону (CI)
python scripts/check_commits.py --file FILE         одне повідомлення (hook commit-msg)
"""

import re
import subprocess
import sys
from pathlib import Path

PATTERN = re.compile(
    r"(feat|fix|docs|test|refactor|perf|build|ci|chore|style|revert)"
    r"(\([a-z0-9-]+\))?!?: \S.{0,99}"
)


def subjects() -> list[str]:
    if len(sys.argv) == 3 and sys.argv[1] == "--file":
        return Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()[:1]
    if len(sys.argv) == 2:
        command = ["git", "log", "--no-merges", "--format=%s", sys.argv[1]]
        output = subprocess.run(command, check=True, capture_output=True).stdout
        return output.decode("utf-8").splitlines()
    sys.exit(__doc__)


def main() -> None:
    # git створює такі повідомлення сам, коли мердж чи revert роблять локально
    bad = [s for s in subjects() if not PATTERN.fullmatch(s) and not s.startswith("Merge ")]
    for subject in bad:
        print(f"Не за форматом: {subject}")
    if bad:
        sys.exit("Потрібно «тип: опис», наприклад «feat: add booking limit»")


if __name__ == "__main__":
    main()
