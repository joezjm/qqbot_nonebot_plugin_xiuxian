"""Legacy connection API on top of the same MySQL unit of work as repositories.

Old game/Web adapters use ``backend.connect()`` with sqlite3-like cursors. This
adapter keeps that boundary on the selected MySQL schema; it never opens a
legacy engine file. Schema changes remain restricted to the pre-installed DDL, as in
``MySQLUnitOfWork``. A failed statement cannot be followed by a partial commit.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable
import re

from .mysql_settings import read_settings
from .mysql_uow import MySQLUnitOfWork

_READ_SQL = re.compile(r"^\s*(?:SELECT|PRAGMA|EXPLAIN|SHOW)\b", re.IGNORECASE)
_SCHEMA_SQL = re.compile(r"^\s*(?:CREATE\s+(?:TABLE|INDEX|TRIGGER)|ALTER\s+TABLE|DROP\s+TRIGGER)\b", re.IGNORECASE)


class MySQLCursor:
    def __init__(self, connection: "MySQLConnection") -> None:
        self.connection = connection
        self._result = None

    def execute(self, sql: str, params: Any = None) -> "MySQLCursor":
        self._result = self.connection._execute(sql, params)
        return self

    def executemany(self, sql: str, rows: Iterable[Any]) -> "MySQLCursor":
        self._result = self.connection._executemany(sql, rows)
        return self

    def fetchone(self):
        return self._result.fetchone() if self._result is not None else None

    def fetchall(self):
        return self._result.fetchall() if self._result is not None else []

    def fetchmany(self, size: int = 1):
        return self._result.fetchmany(size) if self._result is not None else []

    @property
    def description(self):
        return getattr(self._result, "description", None)

    @property
    def rowcount(self) -> int:
        return getattr(self._result, "rowcount", -1)

    @property
    def lastrowid(self) -> int:
        return getattr(self._result, "lastrowid", 0)

    def close(self) -> None:
        # Result rows are buffered by the unit of work. Its physical cursors
        # are closed with the transaction rather than invalidating this proxy.
        self._result = None

    def __iter__(self):
        return iter(self.fetchall())

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


class MySQLConnection:
    def __init__(self, database: str | Path, *args, read_only: bool = False, **kwargs) -> None:
        if args:
            raise TypeError("positional legacy engine connection options are not supported on MySQL")
        timeout = float(kwargs.pop("timeout", 30))
        for key in ("check_same_thread", "detect_types", "uri", "cached_statements"):
            kwargs.pop(key, None)
        if kwargs:
            raise TypeError(f"unsupported MySQL connection options: {', '.join(sorted(kwargs))}")
        self.db_path = Path(database)
        self.row_factory = None
        self._pk_cache: dict[str, list[str]] = {}
        self._read_only = read_only
        self._timeout = timeout
        self._unit: MySQLUnitOfWork | None = None
        self._failed = False
        self._failure: BaseException | None = None
        self._dirty = False
        self._closed = False
        # Lower-cased names of the tables' columns and indexes, read from
        # information_schema in one query each the first time a schema check
        # asks. Migration checks ask for dozens of names; one at a time each
        # cost a round trip and a system-table lookup over the network.
        self._schema_columns: dict[str, set[str]] | None = None
        self._schema_indexes: dict[str, set[str]] | None = None

    def _forget_schema(self) -> None:
        # A write, a failed statement or the end of a transaction may have
        # changed the schema.
        self._schema_columns = None
        self._schema_indexes = None

    def _schema_names(self, kind: str) -> dict[str, set[str]]:
        is_column = kind == "column_name"
        cache = self._schema_columns if is_column else self._schema_indexes
        if cache is not None:
            return cache
        names: dict[str, set[str]] = {}
        source = "columns" if is_column else "statistics"
        for table, name in self.execute(
            f"SELECT table_name, {kind} FROM information_schema.{source} WHERE table_schema = ?",
            (self._active().schema,),
        ).fetchall():
            names.setdefault(str(table).lower(), set()).add(str(name).lower())
        if is_column:
            self._schema_columns = names
        else:
            self._schema_indexes = names
        return names

    def _open(self) -> None:
        unit = MySQLUnitOfWork(self.db_path, read_only=self._read_only, timeout=self._timeout)
        unit.__enter__()
        self._unit = unit
        self._failed = False
        self._dirty = False

    def _active(self) -> MySQLUnitOfWork:
        if self._closed:
            raise RuntimeError("MySQL connection is closed")
        if self._unit is None:
            self._open()
        return self._unit

    @property
    def in_transaction(self) -> bool:
        return bool(self._unit is not None and self._unit.connection is not None
                    and self._unit.connection.in_transaction)

    def cursor(self) -> MySQLCursor:
        if self._closed:
            raise RuntimeError("MySQL connection is closed")
        return MySQLCursor(self)

    def _poisoned(self) -> RuntimeError:
        detail = f": {self._failure!r}" if self._failure is not None else ""
        return RuntimeError(
            "MySQL transaction failed; rollback before further statements" + detail
        )

    def _record_failure(self, exc: BaseException) -> None:
        # Without pending writes there is nothing partial to commit, so the
        # failed transaction is rolled back at once. Module-level legacy
        # managers keep one connection for the life of the bot: a single failed
        # statement must not turn every later read into a poisoned-connection
        # error that hides the real cause.
        if self._dirty:
            self._failed = True
            self._failure = exc
        else:
            self.rollback()

    def _execute(self, sql: str, params: Any = None):
        if self._failed:
            raise self._poisoned()
        try:
            unit = self._active()
            result = unit.execute(sql, () if params is None else params)
            # SELECT results are buffered inside MySQLUnitOfWork.execute. Module-
            # level legacy managers can live for the life of the bot, so idle
            # reads and no-op schema checks cannot reserve a pooled connection.
            if not self._dirty and not unit._alias_schemas and (
                _READ_SQL.match(sql) or (_SCHEMA_SQL.match(sql) and result.rowcount == 0)
            ):
                unit.__exit__(None, None, None)
                self._unit = None
            elif not _READ_SQL.match(sql) and not _SCHEMA_SQL.match(sql):
                self._dirty = True
                self._forget_schema()
            elif result.rowcount:
                self._forget_schema()
            return result
        except BaseException as exc:
            self._record_failure(exc)
            self._forget_schema()
            raise

    def _executemany(self, sql: str, params: Iterable[Any]):
        if self._failed:
            raise self._poisoned()
        try:
            result = self._active().executemany(sql, params)
            if not _READ_SQL.match(sql) and not _SCHEMA_SQL.match(sql):
                self._dirty = True
                self._forget_schema()
            return result
        except BaseException as exc:
            self._record_failure(exc)
            self._forget_schema()
            raise

    def execute(self, sql: str, params: Any = None) -> MySQLCursor:
        return self.cursor().execute(sql, params)

    def executemany(self, sql: str, rows: Iterable[Any]) -> MySQLCursor:
        return self.cursor().executemany(sql, rows)

    def commit(self) -> None:
        if self._failed:
            self.rollback()
            detail = f": {self._failure!r}" if self._failure is not None else ""
            raise RuntimeError(
                "MySQL transaction failed; partial changes were rolled back" + detail
            )
        unit = self._unit
        if unit is None:
            return
        try:
            unit.__exit__(None, None, None)
        finally:
            self._unit = None
            self._forget_schema()

    def rollback(self) -> None:
        unit = self._unit
        self._forget_schema()
        if unit is None:
            self._failed = False
            return
        try:
            unit.__exit__(RuntimeError, RuntimeError("rollback"), None)
        finally:
            self._unit = None
            self._failed = False

    def close(self) -> None:
        unit = self._unit
        self._unit = None
        self._closed = True
        self._forget_schema()
        if unit is not None:
            unit.__exit__(RuntimeError, RuntimeError("connection closed"), None)

    def __del__(self) -> None:
        # A connection that did a write holds a pooled session until commit or
        # close. Callers that forget both (module-level managers, scripts,
        # tests) must not keep the session forever: release it once this
        # object becomes unreachable.
        try:
            self.close()
        except Exception:  # noqa: BLE001 - nothing useful to do during cleanup
            pass

    def table_exists(self, table_name: str) -> bool:
        return bool(self._schema_names("column_name").get(table_name.lower()))

    def index_exists(self, table_name: str, index_name: str) -> bool:
        """Whether the migration step created this index (units of work never do)."""
        return index_name.lower() in self._schema_names("index_name").get(table_name.lower(), set())

    def list_tables(self) -> list[str]:
        return [str(row[0]) for row in self.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = ? "
            "AND table_type = 'BASE TABLE' ORDER BY table_name",
            (self._active().schema,),
        ).fetchall()]

    def table_info(self, table_name: str) -> list[tuple[Any, ...]]:
        if not table_name.replace("_", "").isalnum():
            raise ValueError("invalid table name")
        return [tuple(row) for row in self.execute(f'PRAGMA table_info("{table_name}")').fetchall()]

    def column_names(self, table_name: str) -> list[str]:
        return [str(row[1]) for row in self.table_info(table_name)]

    def column_exists(self, table_name: str, column_name: str) -> bool:
        return str(column_name).lower() in {str(name).lower() for name in self.column_names(table_name)}

    def get_primary_key_columns(self, table_name: str) -> list[str]:
        key = table_name.lower()
        if key not in self._pk_cache:
            self._pk_cache[key] = [name for _, name in sorted(
                (int(row[5]), str(row[1])) for row in self.table_info(table_name) if row[5]
            )]
        return self._pk_cache[key]

    def __enter__(self):
        self._active()
        return self

    def __exit__(self, exc_type, _exc, _traceback) -> None:
        try:
            if exc_type is None:
                self.commit()
            else:
                self.rollback()
        finally:
            self.close()


__all__ = ["MySQLConnection", "MySQLCursor"]
