"""Shared fixtures of the MySQL-backed test suite.

Tests run against the existing local database (``XIUXIAN_MYSQL_USER`` plus
``XIUXIAN_MYSQL_SOCKET`` or ``XIUXIAN_MYSQL_HOST``) and never create tables.
The local database holds test data only.  All tests share its tables, so the
autouse fixture below empties, before and after every test, the tables the
test file writes to directly: each test then starts from the same empty state
the per-test SQLite file used to give it.
"""

from __future__ import annotations

import os
import pathlib
import re

import pytest

try:
    import mysql.connector
except ImportError:  # pragma: no cover - the connector is a hard dependency
    mysql.connector = None  # type: ignore[assignment]

MYSQL_CONFIGURED = bool(
    mysql.connector is not None
    and os.environ.get("XIUXIAN_MYSQL_USER")
    and (os.environ.get("XIUXIAN_MYSQL_SOCKET") or os.environ.get("XIUXIAN_MYSQL_HOST"))
)
INSERT_TABLE = re.compile(r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+[`\"']?(\w+)", re.IGNORECASE)
SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")


def _quote(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _connect():
    settings = {"user": os.environ["XIUXIAN_MYSQL_USER"], "autocommit": True}
    if os.environ.get("XIUXIAN_MYSQL_SOCKET"):
        settings["unix_socket"] = os.environ["XIUXIAN_MYSQL_SOCKET"]
    else:
        settings["host"] = os.environ["XIUXIAN_MYSQL_HOST"]
        settings["port"] = int(os.environ.get("XIUXIAN_MYSQL_PORT", "3306"))
    if "XIUXIAN_MYSQL_PASSWORD" in os.environ:
        settings["password"] = os.environ["XIUXIAN_MYSQL_PASSWORD"]
    return mysql.connector.connect(**settings)


def _locate(cursor, tables: set[str]) -> list[tuple[str, str]]:
    """``(schema, table)`` of the tables the file inserts into, in a stable order."""
    if not tables:
        return []
    placeholders = ",".join(["%s"] * len(tables))
    cursor.execute(
        "SELECT TABLE_SCHEMA, TABLE_NAME FROM information_schema.TABLES "
        f"WHERE TABLE_SCHEMA IN {SCHEMAS} AND TABLE_NAME IN ({placeholders}) ORDER BY TABLE_NAME",
        tuple(sorted(tables)),
    )
    return [(schema, name) for schema, name in cursor.fetchall()]


def _empty(cursor, located: list[tuple[str, str]]) -> None:
    for schema, name in located:
        try:
            cursor.execute(f"DELETE FROM {_quote(schema)}.{_quote(name)}")
        except mysql.connector.Error:
            # A table another session still holds (an open unit of work in
            # this process) keeps its rows after the bounded wait; the test
            # then reports a duplicate instead of the whole run stalling.
            cursor.connection.rollback()


def _release_idle_sessions() -> None:
    """Close the pooled sessions of this process before emptying tables.

    An idle pooled session keeps its transaction open, and with it the
    metadata lock on every table it touched; an emptying ``DELETE`` would wait
    for that lock.
    """
    try:
        from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_uow
    except Exception:  # noqa: BLE001 - nothing to release when the module is unavailable
        return
    pool = getattr(mysql_uow, "_pool", None)
    if pool is not None:
        try:
            while True:
                pooled = pool.get_connection()
                try:
                    pooled._cnx.close()
                finally:
                    pooled.close()  # back into the (soon discarded) pool
        except Exception:  # noqa: BLE001 - PoolError once no idle session is left
            pass
    mysql_uow.close_pool()


@pytest.fixture(autouse=True)
def _tables_the_test_writes_to_start_empty(request):
    """Empty the tables the test file inserts into, before and after the test."""
    if not MYSQL_CONFIGURED:
        yield
        return
    try:
        source = pathlib.Path(request.node.path).read_text(encoding="utf-8")
    except OSError:
        source = ""
    tables = set(INSERT_TABLE.findall(source))
    if not tables:
        yield
        return
    connection = _connect()
    cursor = connection.cursor()
    try:
        # Bound the wait for a table lock; the server default is one day.
        cursor.execute("SET SESSION lock_wait_timeout = 2")
        located = _locate(cursor, tables)
        _release_idle_sessions()
        _empty(cursor, located)
        try:
            yield
        finally:
            _release_idle_sessions()
            _empty(cursor, located)
    finally:
        cursor.close()
        connection.close()
