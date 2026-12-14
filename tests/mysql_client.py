"""MySQL stand-in for the direct database access of tests.

Tests used to open the legacy engine file of a test with ``mysql_client.connect`` to seed
rows or to check what the code wrote.  MySQL is the only engine now, so this
module gives the same call shape on the MySQL schema that the logical database
name maps to (``tests/conftest.py`` drops those schemas after each test).

    from tests import mysql_client

    connection = mysql_client.connect(self.db_path)

Statements are written in the same dialect as the code under test: the
connection rewrites ``?`` parameters and legacy SQL text for MySQL.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend

Error = db_backend.Error
OperationalError = db_backend.OperationalError
IntegrityError = db_backend.IntegrityError
DatabaseError = db_backend.DatabaseError
ProgrammingError = db_backend.ProgrammingError
DataError = db_backend.DataError
Row = db_backend.Row
Binary = bytes
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_connection import MySQLConnection as Connection


def connect(database: str | Path, *args: Any, **kwargs: Any):
    """Open the MySQL schema of ``database``; legacy engine-only options are ignored."""
    kwargs.pop("check_same_thread", None)
    kwargs.pop("isolation_level", None)
    kwargs.pop("timeout", None)
    kwargs.pop("row_factory", None)
    connection = db_backend.connect(Path(str(database)), *args, **kwargs)
    connection.row_factory = Row
    return connection


_CREATE_TABLE_RE = __import__("re").compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(?:[A-Za-z0-9_]+\.)?([A-Za-z0-9_]+)", __import__("re").IGNORECASE)


def require_tables(database: str | Path, statements: Any) -> None:
    """Assert the tables named by ``statements`` exist; never create anything.

    Tests run against the existing local database, so a setup step that used
    to create a table now only checks that the table is there.
    """
    from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend

    missing = []
    for statement in statements or ():
        match = _CREATE_TABLE_RE.search(str(statement))
        if match and not db_backend.table_exists(Path(str(database)), match.group(1)):
            missing.append(match.group(1))
    if missing:
        raise AssertionError(f"测试依赖的表在 {database} 中不存在（测试不会建表）: {', '.join(sorted(set(missing)))}")
