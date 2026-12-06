"""SQL dialect boundary for the SQLite -> MySQL migration.

This module is the single place that knows how a SQL statement has to be
shaped for a concrete database engine.  It is deliberately a **standalone
source file**: ``backend.py`` and ``uow.py`` keep supporting source-file
loading (see ``tests/test_db_backend.py``), so nothing here may import the
plugin package.

Scope of P0 (this file today)
-----------------------------
The dialect covers the *pure* transformations only — identifier quoting,
placeholder rewriting, the PostgreSQL-shaped compatibility rewrites that the
legacy SQL relies on, date expressions, transaction statements, metadata
queries and parameter binding.  Connection establishment and engine-specific
session state stay in ``backend.py`` / ``uow.py`` until the backends are
actually switched over (P1 onwards).

Placeholder decision
--------------------
Both dialects bind **qmark** (``?``) parameters.

* The unit-of-work layer already writes 8,884 qmark placeholders, and every
  ``DatabaseUnitOfWork.execute`` call passes SQL straight to the driver.
* A qmark driver keeps literal ``%`` (``LIKE '%x%'``, ``DATE_FORMAT('%Y')``)
  free of driver-level ``%%`` escaping, which would otherwise touch hundreds
  of statements.
* Only the PostgreSQL-shaped ``%s`` at the compatibility boundary is rewritten.

MySQL therefore uses ``mysql-connector-python`` with a prepared cursor
(``conn.cursor(prepared=True)``), whose paramstyle is ``qmark``.
"""

from __future__ import annotations

import abc
import re
from typing import Any, Iterator

__all__ = [
    "Dialect",
    "MySQLDialect",
    "SQLiteDialect",
    "available_dialects",
    "get_dialect",
]

# ---------------------------------------------------------------------------
# SQL text segmentation
# ---------------------------------------------------------------------------

# Rewrites below must never touch string literals or comments: a literal
# ``'%s'`` is data, not a placeholder.
_BTRIM_RE = re.compile(r"\bbtrim\s*\(", flags=re.IGNORECASE)
_ILIKE_RE = re.compile(r"\bILIKE\b", flags=re.IGNORECASE)
_NULLS_LAST_RE = re.compile(r"\s+NULLS\s+LAST\b", flags=re.IGNORECASE)
_SKIP_LOCKED_RE = re.compile(r"\s+FOR\s+UPDATE\s+SKIP\s+LOCKED\b", flags=re.IGNORECASE)
_SET_LOCAL_RE = re.compile(r"^\s*SET\s+LOCAL\b.*$", flags=re.IGNORECASE | re.DOTALL)


def sql_segments(sql: str) -> Iterator[tuple[bool, str]]:
    """Yield ``(is_code, text)`` segments without parsing protected SQL text."""
    start = 0
    index = 0
    length = len(sql)

    while index < length:
        char = sql[index]
        next_char = sql[index + 1] if index + 1 < length else ""
        if char not in {"'", '"'} and not (char == "-" and next_char == "-") and not (
            char == "/" and next_char == "*"
        ):
            index += 1
            continue

        if start < index:
            yield True, sql[start:index]

        protected_start = index
        if char in {"'", '"'}:
            quote = char
            index += 1
            while index < length:
                if sql[index] != quote:
                    index += 1
                    continue
                if index + 1 < length and sql[index + 1] == quote:
                    index += 2
                    continue
                index += 1
                break
        elif char == "-":
            newline = sql.find("\n", index + 2)
            index = length if newline < 0 else newline
        else:
            comment_end = sql.find("*/", index + 2)
            index = length if comment_end < 0 else comment_end + 2

        yield False, sql[protected_start:index]
        start = index

    if start < length:
        yield True, sql[start:]


# MySQL DECIMAL(65,0) holds 65 decimal digits; int64 fits far inside it.
DECIMAL_65_MAX = 10 ** 65 - 1
INT64_MIN = -(2 ** 63)
INT64_MAX = 2 ** 63 - 1


# ---------------------------------------------------------------------------
# Dialect contract
# ---------------------------------------------------------------------------


class Dialect(abc.ABC):
    """Everything the persistence layer may need to differ between engines."""

    name: str = ""

    # -- identifiers -------------------------------------------------------

    @abc.abstractmethod
    def quote_ident(self, name: str) -> str:
        """Quote one identifier."""

    @abc.abstractmethod
    def qualify_ident(self, schema: str, name: str) -> str:
        """Qualify an identifier with a schema/database name."""

    # -- SQL text ----------------------------------------------------------

    @abc.abstractmethod
    def convert_sql(self, sql: str) -> str:
        """Adapt a compatibility-boundary statement for this engine."""

    # -- expressions -------------------------------------------------------

    @abc.abstractmethod
    def date_expression(self, value_sql: str) -> str:
        """Expression yielding the date part of ``value_sql``."""

    @abc.abstractmethod
    def now_expression(self) -> str:
        """Expression yielding the current timestamp with sub-second precision."""

    # -- transactions ------------------------------------------------------

    @abc.abstractmethod
    def begin_statement(self, *, immediate: bool) -> str:
        """Statement that opens a transaction with the requested locking intent."""

    # -- metadata ----------------------------------------------------------

    @abc.abstractmethod
    def table_names_query(self) -> tuple[str, tuple[Any, ...]]:
        """Query returning the user table names of the current database."""

    @abc.abstractmethod
    def column_names_query(self, table: str) -> tuple[str, tuple[Any, ...]]:
        """Query returning the column names of ``table`` in declaration order."""

    @abc.abstractmethod
    def primary_key_query(self, table: str) -> tuple[str, tuple[Any, ...]]:
        """Query returning primary-key column names in key order."""

    # -- binding -----------------------------------------------------------

    @abc.abstractmethod
    def adapt_param(self, value: Any) -> Any:
        """Normalize one bound parameter for this engine."""


class SQLiteDialect(Dialect):
    """SQLite behaviour, byte-for-byte identical to the pre-refactor backend.

    The PostgreSQL-shaped input rewrites (``btrim``, ``ILIKE``, ``NULLS LAST``,
    ``FOR UPDATE SKIP LOCKED``, ``SET LOCAL``) exist because the historical SQL
    was written for PostgreSQL and later ported down.  They are kept verbatim
    so the refactor cannot change what SQLite executes.
    """

    name = "sqlite"

    def quote_ident(self, name: str) -> str:
        return '"' + str(name).replace('"', '""') + '"'

    def qualify_ident(self, schema: str, name: str) -> str:
        # SQLite has no schemas; attached databases are addressed separately.
        return self.quote_ident(name)

    def convert_sql(self, sql: str) -> str:
        sql = str(sql or "")
        if _SET_LOCAL_RE.fullmatch(sql):
            return "SELECT 1"
        return "".join(
            self._convert_code(text) if is_code else text
            for is_code, text in sql_segments(sql)
        )

    @staticmethod
    def _convert_code(sql: str) -> str:
        sql = _BTRIM_RE.sub("trim(", sql)
        sql = _ILIKE_RE.sub("LIKE", sql)
        sql = _NULLS_LAST_RE.sub("", sql)
        sql = _SKIP_LOCKED_RE.sub("", sql)
        return sql.replace("%s", "?")

    def date_expression(self, value_sql: str) -> str:
        return f"substr(CAST({value_sql} AS TEXT), 1, 10)"

    def now_expression(self) -> str:
        return "strftime('%Y-%m-%d %H:%M:%f','now')"

    def begin_statement(self, *, immediate: bool) -> str:
        return "BEGIN IMMEDIATE" if immediate else "BEGIN"

    def table_names_query(self) -> tuple[str, tuple[Any, ...]]:
        return (
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name",
            (),
        )

    def column_names_query(self, table: str) -> tuple[str, tuple[Any, ...]]:
        return f"PRAGMA table_info({self.quote_ident(table)})", ()

    def primary_key_query(self, table: str) -> tuple[str, tuple[Any, ...]]:
        return f"PRAGMA table_info({self.quote_ident(table)})", ()

    def adapt_param(self, value: Any) -> Any:
        try:
            from .number_binding import bind_sqlite_param
        except ImportError:  # source-file loading has no package context
            from pathlib import Path

            bind_sqlite_param = _load_bind_sqlite_param(Path(__file__))
        return bind_sqlite_param(value)


class MySQLDialect(Dialect):
    """MySQL 8.0.36+ behaviour.

    Differences that matter for this codebase:

    * ``FOR UPDATE SKIP LOCKED`` is native, so the compatibility rewrite that
      strips it for SQLite is **not** applied here.
    * ``SET LOCAL`` does not exist; it is folded into a no-op statement exactly
      like the SQLite path so callers keep working unchanged.
    * Parameters beyond ``DECIMAL(65,0)`` are refused instead of being
      silently stringified: a loud failure beats a lost balance.
    """

    name = "mysql"

    def quote_ident(self, name: str) -> str:
        return "`" + str(name).replace("`", "``") + "`"

    def qualify_ident(self, schema: str, name: str) -> str:
        return f"{self.quote_ident(schema)}.{self.quote_ident(name)}"

    def convert_sql(self, sql: str) -> str:
        sql = str(sql or "")
        if _SET_LOCAL_RE.fullmatch(sql):
            return "SELECT 1"
        return "".join(
            self._convert_code(text) if is_code else text
            for is_code, text in sql_segments(sql)
        )

    @staticmethod
    def _convert_code(sql: str) -> str:
        sql = _BTRIM_RE.sub("TRIM(", sql)
        sql = _ILIKE_RE.sub("LIKE", sql)
        sql = _NULLS_LAST_RE.sub("", sql)
        # MySQL 8 supports FOR UPDATE SKIP LOCKED natively: keep it.
        return sql.replace("%s", "?")

    def date_expression(self, value_sql: str) -> str:
        return f"DATE({value_sql})"

    def now_expression(self) -> str:
        return "NOW(6)"

    def begin_statement(self, *, immediate: bool) -> str:
        # InnoDB has row locks, not a database-wide write lock.  ``immediate``
        # requests the closest portable equivalent for the migration window;
        # the real serialization strategy is settled in P4.
        if immediate:
            return "SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"
        return "START TRANSACTION"

    def table_names_query(self) -> tuple[str, tuple[Any, ...]]:
        return (
            "SELECT TABLE_NAME FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' "
            "ORDER BY TABLE_NAME",
            (),
        )

    def column_names_query(self, table: str) -> tuple[str, tuple[Any, ...]]:
        return (
            "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
            "ORDER BY ORDINAL_POSITION",
            (str(table),),
        )

    def primary_key_query(self, table: str) -> tuple[str, tuple[Any, ...]]:
        return (
            "SELECT COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s "
            "AND CONSTRAINT_NAME = 'PRIMARY' ORDER BY ORDINAL_POSITION",
            (str(table),),
        )

    def adapt_param(self, value: Any) -> Any:
        if isinstance(value, bool) or value is None:
            return value
        if isinstance(value, int):
            if value > DECIMAL_65_MAX or value < -DECIMAL_65_MAX:
                raise ValueError(
                    "numeric value exceeds DECIMAL(65,0) precision"
                )
            return value
        return value


_DIALECTS = {
    "sqlite": SQLiteDialect,
    "mysql": MySQLDialect,
}


def available_dialects() -> tuple[str, ...]:
    return tuple(_DIALECTS)


def get_dialect(name: str | None = "sqlite") -> Dialect:
    """Return a dialect instance; unknown names raise ``ValueError``."""
    key = str(name or "sqlite").strip().lower()
    try:
        factory = _DIALECTS[key]
    except KeyError as exc:
        raise ValueError(
            f"unknown database dialect: {name!r}; available: {', '.join(_DIALECTS)}"
        ) from exc
    return factory()


def _load_bind_sqlite_param(module_path):
    """Load ``number_binding`` without package context (source-file loading)."""
    import importlib.util

    binding_path = module_path.with_name("number_binding.py")
    spec = importlib.util.spec_from_file_location(
        "_xiuxian_numeric_bind_for_dialect", binding_path
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load numeric binding module: {binding_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.bind_sqlite_param
