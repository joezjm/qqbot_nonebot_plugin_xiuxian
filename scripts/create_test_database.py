"""Create (or refresh) the dedicated test schemas next to the real ones.

The test suite runs against schemas whose names carry a prefix (``test_`` by
default) on the same MySQL instance, so the real schemas are never touched.
Every test schema is created from its real counterpart with the same tables
(``CREATE TABLE ... LIKE``) and triggers. The numeric functions are installed
on the first connection the plugin opens.

    XIUXIAN_MYSQL_SOCKET=/path XIUXIAN_MYSQL_USER=user \\
        python scripts/create_test_database.py [--prefix test_] [--refresh]

``--refresh`` drops the test schemas first, so the structure follows a change of
the real one.  Only schemas that carry the prefix are ever dropped.

Credentials are read from the environment, never printed.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import mysql.connector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Test tooling: the plugin itself only reads .env files; the test bootstrap
# bridges the shell environment in, exactly like the test suite does.
import tests  # noqa: E402,F401
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import (  # noqa: E402
    BASE_SCHEMAS,
    MySQLNotConfigured,
    read_settings,
)


def _quote(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def real_schemas(cursor) -> list[str]:
    cursor.execute(
        "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME IN (%s)"
        % ",".join(["%s"] * len(BASE_SCHEMAS)),
        tuple(sorted(BASE_SCHEMAS)),
    )
    return sorted(row[0] for row in cursor.fetchall())


def create(connection, prefix: str, refresh: bool) -> dict[str, tuple[int, int]]:
    cursor = connection.cursor()
    report: dict[str, tuple[int, int]] = {}
    for real in real_schemas(cursor):
        test = prefix + real
        if not test.startswith(prefix) or test in BASE_SCHEMAS:
            raise SystemExit(f"refusing to touch schema {test}")
        if refresh:
            cursor.execute(f"DROP DATABASE IF EXISTS {_quote(test)}")
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS {_quote(test)} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cursor.execute(
            "SELECT TABLE_NAME FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME",
            (real,),
        )
        tables = [row[0] for row in cursor.fetchall()]
        for table in tables:
            cursor.execute(
                f"CREATE TABLE IF NOT EXISTS {_quote(test)}.{_quote(table)} LIKE {_quote(real)}.{_quote(table)}"
            )
        cursor.execute(
            "SELECT TRIGGER_NAME, ACTION_TIMING, EVENT_MANIPULATION, EVENT_OBJECT_TABLE, ACTION_STATEMENT "
            "FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = %s ORDER BY TRIGGER_NAME",
            (real,),
        )
        triggers = 0
        for name, timing, event, table, body in cursor.fetchall():
            # SHOW CREATE TRIGGER answers with several result sets and needs a
            # current database; the definition is rebuilt from the metadata instead
            cursor.execute(f"DROP TRIGGER IF EXISTS {_quote(test)}.{_quote(name)}")
            cursor.execute(
                f"CREATE TRIGGER {_quote(test)}.{_quote(name)} {timing} {event} "
                f"ON {_quote(test)}.{_quote(table)} FOR EACH ROW {body}"
            )
            triggers += 1
        report[test] = (len(tables), triggers)
    connection.commit()
    cursor.close()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--prefix", default="test_")
    parser.add_argument("--refresh", action="store_true", help="drop and recreate the test schemas")
    args = parser.parse_args()
    os.environ.pop("XIUXIAN_MYSQL_SCHEMA_PREFIX", None)  # structure comes from the real schemas
    try:
        settings = read_settings()
    except MySQLNotConfigured as exc:
        print(exc)
        return 2
    connection = mysql.connector.connect(
        **{
            key: settings[key]
            for key in ("user", "password", "unix_socket", "host", "port", "use_pure", "charset")
            if settings.get(key) is not None
        }
    )
    try:
        for schema, (tables, triggers) in create(connection, args.prefix, args.refresh).items():
            print(f"{schema}: {tables} tables, {triggers} triggers")
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
