"""Record the schema the application really builds when it starts.

Static extraction (``extract.py``) reads ``CREATE TABLE`` text out of the source.
It cannot see tables whose SQL is assembled at run time, and it assigns every
table name to a single database although the application creates several tables
(``admin_id_swap_step_receipts``, ``messages``, ...) in more than one of the
five databases. The only reliable witness is the application itself.

This step starts it once on SQLite in a throw-away data directory (the project's
own ``health`` command: filesystem, database, migrations, repositories, jobs,
web), then reads the five database files back and writes
``_build/observed.json``. ``convert.py`` uses it to complete the generated DDL;
``scripts/sqlite_to_mysql/compare_layout.py`` uses it to check a live MySQL.

Nothing is read from or written to a real data directory.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
BUILD = BASE / "_build"
REPO = BASE.parents[2]

DATABASE_FILES = {
    "xiuxian.db": "game_data",
    "player.db": "player_data",
    "trade.db": "trade_data",
    "xiuxian_impart.db": "impart_data",
    "message.db": "message_data",
}

START = (
    "import nonebot; nonebot.init(); "
    "from nonebot_plugin_xiuxian_2.cli import main; "
    "raise SystemExit(main(['health', '--data-dir', {directory!r}]))"
)


def start_application(directory: str) -> None:
    env = {key: value for key, value in os.environ.items() if not key.startswith("XIUXIAN_MYSQL")}
    env["XIUXIAN_DB_BACKEND"] = "sqlite"
    completed = subprocess.run(
        [sys.executable, "-c", START.format(directory=directory)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )
    if completed.returncode != 0:
        tail = "\n".join((completed.stdout + completed.stderr).splitlines()[-25:])
        raise SystemExit(f"application did not start on SQLite (exit {completed.returncode}):\n{tail}")


def read_layout(directory: str) -> dict[str, dict]:
    layout: dict[str, dict] = {}
    for file_name, schema in DATABASE_FILES.items():
        path = Path(directory) / file_name
        tables: dict[str, dict] = {}
        indexes: list[dict] = []
        triggers: list[dict] = []
        views: list[dict] = []
        if path.exists():
            connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                for name, sql in connection.execute(
                    "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\' "
                    "ORDER BY name"
                ):
                    columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{name}")')]
                    tables[name] = {"sql": sql or "", "columns": columns}
                for name, table, sql in connection.execute(
                    "SELECT name, tbl_name, sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL "
                    "ORDER BY tbl_name, name"
                ):
                    indexes.append({"name": name, "table": table, "sql": sql})
                for name, table, sql in connection.execute(
                    "SELECT name, tbl_name, sql FROM sqlite_master WHERE type = 'trigger' ORDER BY name"
                ):
                    triggers.append({"name": name, "table": table, "sql": sql})
                for name, sql in connection.execute(
                    "SELECT name, sql FROM sqlite_master WHERE type = 'view' ORDER BY name"
                ):
                    views.append({"name": name, "sql": sql})
            finally:
                connection.close()
        layout[schema] = {"tables": tables, "indexes": indexes, "triggers": triggers, "views": views}
    return layout


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="xiuxian-observe-") as directory:
        start_application(directory)
        layout = read_layout(directory)
    BUILD.mkdir(exist_ok=True)
    (BUILD / "observed.json").write_text(
        json.dumps({"source": "cli health on SQLite", "schemas": layout}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    for schema, data in layout.items():
        print(
            f"{schema:13} tables={len(data['tables']):4} indexes={len(data['indexes']):4} "
            f"triggers={len(data['triggers']):3} views={len(data['views']):3}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
