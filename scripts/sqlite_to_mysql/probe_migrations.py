#!/usr/bin/env python3
"""Run every start-up migration on MySQL and list the ones that fail.

``migrate`` stops at the first failure, which makes a long list of problems
cost one run each. This applies each migration in its own transaction, keeps
going after a failure, and prints all of them with the first line of the error.

    XIUXIAN_DB_BACKEND=mysql XIUXIAN_MYSQL_USER=root \
    XIUXIAN_MYSQL_SOCKET=/tmp/xiuxian-mysql80/mysql.sock \
    python scripts/sqlite_to_mysql/probe_migrations.py

Run it only against a throw-away instance: successful migrations are committed.
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import nonebot  # noqa: E402

nonebot.init()

from nonebot_plugin_xiuxian_2.bootstrap import build_runtime_context  # noqa: E402
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, MigrationRunner  # noqa: E402
from nonebot_plugin_xiuxian_2.infrastructure.database.backend import get_database_backend  # noqa: E402
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database  # noqa: E402


def first_line(exc: BaseException) -> str:
    text = " ".join(str(exc).split())
    return f"{type(exc).__name__}: {text[:230]}"


LAST_SQL: list[str] = []


def remember_statements() -> None:
    """Keep the last statement sent, so a failure names the SQL that caused it."""
    from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_uow

    original = mysql_uow.MySQLUnitOfWork.execute

    def execute(self, sql, params=()):
        LAST_SQL.append(" ".join(str(sql).split())[:4000])
        del LAST_SQL[:-1]
        return original(self, sql, params)

    mysql_uow.MySQLUnitOfWork.execute = execute


def main() -> int:
    if get_database_backend() != "mysql":
        print("set XIUXIAN_DB_BACKEND=mysql (and the XIUXIAN_MYSQL_* variables)", file=sys.stderr)
        return 2
    migrations = build_migrations()
    remember_statements()
    failures: list[tuple[str, str, str, str]] = []
    applied = already = 0
    with tempfile.TemporaryDirectory(prefix="xiuxian-probe-") as directory:
        context = build_runtime_context(data_dir=directory, legacy_startup=False)
        for spec in context.database.specs():
            selected = migrations_for_database(migrations, spec.key)
            with DatabaseUnitOfWork(spec.path, immediate=True) as uow:
                MigrationRunner(selected, clock=context.clock).ensure_schema(uow)
                done = {row["version"] for row in uow.query_all("SELECT version FROM schema_migrations")}
            for migration in selected:
                if migration.version in done:
                    already += 1
                    continue
                started = time.monotonic()
                try:
                    with DatabaseUnitOfWork(spec.path, immediate=True) as uow:
                        migration.apply(uow)
                        uow.execute(
                            "INSERT INTO schema_migrations(version, name, checksum, applied_at, duration_ms) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (migration.version, migration.name, migration.checksum,
                             context.clock.now().isoformat(), int((time.monotonic() - started) * 1000)),
                        )
                    applied += 1
                except Exception as exc:  # noqa: BLE001 - every failure is the finding
                    failures.append((spec.key, migration.version, migration.name,
                                     first_line(exc) + (f"\n    last SQL: {LAST_SQL[-1]}" if LAST_SQL else "")))
    total = applied + already + len(failures)
    print(f"migrations: {total}  applied now: {applied}  already applied: {already}  failed: {len(failures)}")
    for key, version, name, message in failures:
        print(f"- [{key}] {version} {name}\n    {message}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
