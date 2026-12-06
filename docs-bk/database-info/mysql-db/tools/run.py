"""One-shot regeneration of the MySQL DDL set.

Usage
-----
    python docs-bk/database-info/mysql-db/tools/run.py

Runs extract -> docs -> config_columns -> observe -> convert -> verify in order
and stops on the first failure, so a stale ``_build/*.json`` can never mask an
extraction problem. ``observe`` starts the application once on SQLite to record
the tables it really creates (about a minute).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
STEPS = ["extract.py", "docs.py", "config_columns.py", "observe.py", "convert.py", "verify.py"]


def main() -> int:
    for step in STEPS:
        path = TOOLS / step
        print(f"\n=== {step} ===", flush=True)
        completed = subprocess.run([sys.executable, str(path)], cwd=TOOLS.parent)
        if completed.returncode != 0:
            print(f"{step} failed with exit code {completed.returncode}", file=sys.stderr)
            return completed.returncode
    print("\nall steps passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
