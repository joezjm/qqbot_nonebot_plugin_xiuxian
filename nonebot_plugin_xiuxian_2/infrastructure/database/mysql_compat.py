"""SQLite-statement compatibility for the MySQL unit of work.

About 1,800 call sites send SQLite-only statements through the unit of work:
``PRAGMA table_info`` (~470), ``sqlite_master`` lookups (272), ``CREATE TABLE
IF NOT EXISTS`` (986), ``CREATE INDEX IF NOT EXISTS`` (107) and ``ALTER TABLE
... ADD COLUMN`` (210). They are handled at this single choke point instead of
being rewritten one by one, which keeps the diff small and, more importantly,
makes one safety rule hold everywhere:

    a statement that MySQL would treat as DDL is never executed while the
    transaction already did work, because MySQL commits implicitly on DDL.

Everything here is pure text work: matching a statement and turning it into an
``information_schema`` query. No I/O.
"""

from __future__ import annotations

import re
from typing import Any, NamedTuple

_TABLE_INFO_RE = re.compile(
    r"^\s*PRAGMA\s+(?:(?P<schema>[A-Za-z_]\w*|\"[^\"]+\"|`[^`]+`|\[[^\]]+\])\s*\.\s*)?"
    r"(?P<kind>table_info|table_xinfo)\s*\(\s*"
    r"(?P<table>\"[^\"]+\"|`[^`]+`|\[[^\]]+\]|[A-Za-z_]\w*|[\u4e00-\u9fa5]\w*)\s*\)\s*;?\s*$",
    re.IGNORECASE,
)
_PRAGMA_RE = re.compile(r"^\s*PRAGMA\s+(?P<rest>.+?)\s*;?\s*$", re.IGNORECASE | re.DOTALL)

_IDENT = r"(?:`[^`]+`|\"[^\"]+\"|\[[^\]]+\]|[\w\u4e00-\u9fa5]+)"
_QUALIFIED = rf"(?:(?P<schema>{_IDENT})\s*\.\s*)?(?P<name>{_IDENT})"
_CREATE_TABLE_RE = re.compile(
    r"^\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?" + _QUALIFIED + r"\s*(\(.*)$",
    re.IGNORECASE | re.DOTALL,
)
_CREATE_INDEX_RE = re.compile(
    r"^\s*CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    rf"(?P<index>{_IDENT})\s+ON\s+" + _QUALIFIED + r"\s*\(.+$",
    re.IGNORECASE | re.DOTALL,
)
_ALTER_ADD_RE = re.compile(
    r"^\s*ALTER\s+TABLE\s+" + _QUALIFIED + r"\s+ADD\s+(?:COLUMN\s+)?(?P<column>[^\s(,]+)",
    re.IGNORECASE | re.DOTALL,
)
# Any other statement MySQL treats as DDL.
_OTHER_DDL_RE = re.compile(
    r"^\s*(CREATE\s+(?:TEMPORARY\s+)?(?:TABLE|INDEX|UNIQUE\s+INDEX|TRIGGER|VIEW)|"
    r"DROP\s+(?:TABLE|INDEX|TRIGGER|VIEW)|ALTER\s+TABLE|RENAME\s+TABLE|TRUNCATE)\b",
    re.IGNORECASE,
)

_TABLE_INFO_SQL = """
SELECT
  ORDINAL_POSITION - 1 AS cid,
  COLUMN_NAME AS name,
  UPPER(DATA_TYPE) AS type,
  IF(IS_NULLABLE = 'NO', 1, 0) AS `notnull`,
  COLUMN_DEFAULT AS dflt_value,
  IF(COLUMN_KEY = 'PRI', 1, 0) AS pk
FROM information_schema.columns
WHERE table_schema = %s AND table_name = %s
ORDER BY ORDINAL_POSITION
"""

_SCHEMA_OBJECTS_SQL = """
SELECT 'table' AS type, TABLE_NAME AS name, TABLE_NAME AS tbl_name, 0 AS rootpage, NULL AS `sql`
FROM information_schema.tables
WHERE table_schema = {schema} AND table_type = 'BASE TABLE'
UNION ALL
SELECT 'index', index_name, table_name, 0, NULL
FROM (
  SELECT index_name, table_name, MIN(seq_in_index) AS seq
  FROM information_schema.statistics
  WHERE table_schema = {schema}
  GROUP BY index_name, table_name
) indexes
ORDER BY type, name
"""
_TEMP_SCHEMA = "(SELECT 'main' AS db)"  # unused placeholder for clarity

_BARE_SQL_COLUMN_RE = re.compile(r"(?<![\w.`])sql(?![\w`(])", re.IGNORECASE)


SQLITE_MASTER_RE = re.compile(
    # optional "<qualifier>." then sqlite_master itself
    r"(?<![\w.])(?:(?:(?P<schema>main|temp|player_data|game_data|trade_data|impart_data|message_data)"
    r"|(?P<quoted>[A-Za-z_]\w*))\s*\.\s*)?sqlite_master\b",
    re.IGNORECASE,
)


class TableInfo(NamedTuple):
    schema: str
    table: str
    extended: bool  # table_xinfo adds the "hidden" column


class IndexTarget(NamedTuple):
    index: str
    schema: str
    table: str


class TableTarget(NamedTuple):
    schema: str | None  # None = current database
    table: str


class ColumnTarget(NamedTuple):
    schema: str | None
    table: str
    column: str


def strip_ident(token: str | None) -> str | None:
    if token is None:
        return None
    text = token.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "`", "'"}:
        text = text[1:-1]
    elif len(text) >= 2 and text[0] == "[" and text[-1] == "]":
        text = text[1:-1]
    return text.strip()


def is_ddl(sql: str) -> bool:
    return bool(_OTHER_DDL_RE.match(str(sql)))


def table_info(sql: str, default_schema: str) -> TableInfo | None:
    match = _TABLE_INFO_RE.match(str(sql))
    if match is None:
        return None
    schema = strip_ident(match.group("schema")) or default_schema
    return TableInfo(schema, strip_ident(match.group("table")) or "", match.group("kind").lower() == "table_xinfo")


def table_info_sql(info: TableInfo) -> str:
    if info.extended:
        return _TABLE_INFO_SQL.replace("AS pk\n", "AS pk, 0 AS hidden\n")
    return _TABLE_INFO_SQL


def pragma_setting(sql: str) -> str | None:
    """The name of a setting pragma (``PRAGMA busy_timeout=5000``), if it is one."""
    match = _PRAGMA_RE.match(str(sql))
    if match is None:
        return None
    return match.group("rest").split("=", 1)[0].split("(", 1)[0].strip().lower()


def create_table(sql: str) -> TableTarget | None:
    match = _CREATE_TABLE_RE.match(str(sql))
    if match is None:
        return None
    return TableTarget(strip_ident(match.group("schema")), strip_ident(match.group("name")) or "")


def create_index(sql: str) -> IndexTarget | None:
    match = _CREATE_INDEX_RE.match(str(sql))
    if match is None:
        return None
    return IndexTarget(
        strip_ident(match.group("index")) or "",
        strip_ident(match.group("schema")) or "",
        strip_ident(match.group("name")) or "",
    )


def alter_add(sql: str) -> ColumnTarget | None:
    match = _ALTER_ADD_RE.match(str(sql))
    if match is None:
        return None
    return ColumnTarget(
        strip_ident(match.group("schema")), strip_ident(match.group("name")) or "", strip_ident(match.group("column")) or ""
    )


def rewrite_sqlite_master(sql: str, current_schema: str, schema_of_alias) -> str:
    """Replace ``sqlite_master`` with an information_schema derived table.

    ``main.sqlite_master`` and bare ``sqlite_master`` mean the current schema;
    a qualified name is an ATTACH alias and goes through ``schema_of_alias``.
    String literals and comments are left alone. The ``sql`` column is NULL:
    callers that look for a column inside the DDL text conclude "missing" and
    try ``ALTER TABLE ... ADD COLUMN``, which the unit of work turns into a
    no-op when the column already exists.
    """
    from .dialect import sql_segments

    def replacement(match: re.Match) -> str:
        qualifier = (match.group("schema") or match.group("quoted") or "").lower()
        schema = current_schema if qualifier in {"", "main", "temp"} else schema_of_alias(qualifier)
        return "(" + _SCHEMA_OBJECTS_SQL.format(schema=f"'{schema}'").strip() + ") sqlite_master"

    out = []
    for is_code, text in sql_segments(str(sql)):
        if is_code:
            text = SQLITE_MASTER_RE.sub(replacement, text)
            # ``sql`` (the DDL text column) is a reserved word in MySQL 8.0;
            # the caller's own ``SELECT sql FROM sqlite_master`` needs quoting.
            text = _BARE_SQL_COLUMN_RE.sub("`sql`", text)
        out.append(text)
    return "".join(out)


def sqlite_master_target(sql: str) -> bool:
    """True when the statement reads ``sqlite_master`` in code (not in a literal)."""
    from .dialect import sql_segments

    return any(is_code and "sqlite_master" in text.lower() for is_code, text in sql_segments(str(sql)))


__all__ = [
    "ColumnTarget",
    "IndexTarget",
    "TableInfo",
    "TableTarget",
    "alter_add",
    "create_index",
    "create_table",
    "is_ddl",
    "pragma_setting",
    "rewrite_sqlite_master",
    "sqlite_master_target",
    "strip_ident",
    "table_info",
    "table_info_sql",
]
