"""legacy engine-statement compatibility for the MySQL unit of work.

About 1,800 call sites send legacy engine-only statements through the unit of work:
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
# ``PRAGMA [schema.]index_list(table)`` / ``index_info(index)``: index shape checks.
_INDEX_PRAGMA_RE = re.compile(
    r"^\s*PRAGMA\s+(?:(?P<schema>[A-Za-z_]\w*|\"[^\"]+\"|`[^`]+`|\[[^\]]+\])\s*\.\s*)?"
    r"(?P<kind>index_list|index_info)\s*\(\s*"
    r"(?P<target>\"[^\"]+\"|`[^`]+`|\[[^\]]+\]|[A-Za-z_]\w*)\s*\)\s*;?\s*$",
    re.IGNORECASE | re.DOTALL,
)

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
_CREATE_TRIGGER_RE = re.compile(
    r"^\s*CREATE\s+(?:TEMP(?:ORARY)?\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?" + _QUALIFIED + r"\b",
    re.IGNORECASE,
)
_DROP_TRIGGER_RE = re.compile(
    r"^\s*DROP\s+TRIGGER\s+(?P<if_exists>IF\s+EXISTS\s+)?" + _QUALIFIED + r"\s*;?\s*$",
    re.IGNORECASE,
)
# One element of an index column list that is just a column: optional
# ``COLLATE x`` and ``ASC``/``DESC``. Anything else is an expression.
_PLAIN_INDEX_COLUMN_RE = re.compile(
    rf"^{_IDENT}(?:\s+COLLATE\s+\w+)?(?:\s+(?:ASC|DESC))?$", re.IGNORECASE
)
# Any other statement MySQL treats as DDL.
_OTHER_DDL_RE = re.compile(
    r"^\s*(CREATE\s+(?:TEMPORARY\s+)?(?:TABLE|INDEX|UNIQUE\s+INDEX|TRIGGER|VIEW)|"
    r"DROP\s+(?:TABLE|INDEX|TRIGGER|VIEW)|ALTER\s+TABLE|RENAME\s+TABLE|TRUNCATE)\b",
    re.IGNORECASE,
)

_TABLE_INFO_SQL = """
SELECT
  c.ORDINAL_POSITION - 1 AS cid,
  c.COLUMN_NAME AS name,
  UPPER(c.DATA_TYPE) AS type,
  IF(c.IS_NULLABLE = 'NO', 1, 0) AS `notnull`,
  c.COLUMN_DEFAULT AS dflt_value,
  COALESCE((
    SELECT s.SEQ_IN_INDEX FROM information_schema.statistics s
    WHERE s.table_schema = c.table_schema AND s.table_name = c.table_name
      AND s.index_name = 'PRIMARY' AND s.column_name = c.column_name
  ), 0) AS pk
FROM information_schema.columns c
WHERE c.table_schema = %s AND c.table_name = %s
ORDER BY c.ORDINAL_POSITION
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


_CATALOG_NAME_RE = re.compile(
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


class TriggerTarget(NamedTuple):
    schema: str | None
    name: str
    drop: bool
    if_exists: bool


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


class IndexPragma(NamedTuple):
    schema: str | None
    kind: str
    target: str


# legacy engine columns: seq, name, unique, origin, partial. MySQL has no partial
# indexes, so ``partial`` is always 0 and the origin is always ``c`` (created).
_INDEX_LIST_SQL = """
SELECT 0 AS seq, s.INDEX_NAME AS name, IF(s.NON_UNIQUE = 0, 1, 0) AS `unique`,
  'c' AS origin, 0 AS partial
FROM information_schema.statistics s
WHERE s.table_schema = %s AND s.table_name = %s
GROUP BY s.INDEX_NAME, s.NON_UNIQUE
ORDER BY s.INDEX_NAME
"""
# legacy engine columns: seqno, cid, name. ``cid`` is the 0-based ordinal of the column
# in its table, as ``PRAGMA table_info`` reports it.
_INDEX_INFO_SQL = """
SELECT s.SEQ_IN_INDEX - 1 AS seqno, c.ORDINAL_POSITION - 1 AS cid, s.COLUMN_NAME AS name
FROM information_schema.statistics s
JOIN information_schema.columns c
  ON c.table_schema = s.table_schema AND c.table_name = s.table_name
  AND c.column_name = s.column_name
WHERE s.table_schema = %s AND s.index_name = %s
  AND s.table_name = (
    SELECT MIN(table_name) FROM information_schema.statistics
    WHERE table_schema = %s AND index_name = %s
  )
ORDER BY s.SEQ_IN_INDEX
"""


def index_pragma(sql: str, default_schema: str) -> IndexPragma | None:
    match = _INDEX_PRAGMA_RE.match(str(sql))
    if match is None:
        return None
    return IndexPragma(
        strip_ident(match.group("schema")) or default_schema,
        match.group("kind").lower(),
        strip_ident(match.group("target")) or "",
    )


def index_pragma_sql(info: IndexPragma) -> tuple[str, tuple[str, ...]]:
    """The ``information_schema`` query and its parameters for an index pragma."""
    if info.kind == "index_list":
        return _INDEX_LIST_SQL, (info.schema, info.target)
    return _INDEX_INFO_SQL, (info.schema, info.target, info.schema, info.target)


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


def trigger_statement(sql: str) -> TriggerTarget | None:
    """``CREATE TRIGGER`` / ``DROP TRIGGER`` and the trigger they name."""
    text = str(sql)
    match = _CREATE_TRIGGER_RE.match(text)
    if match is not None:
        return TriggerTarget(strip_ident(match.group("schema")), strip_ident(match.group("name")) or "", False, False)
    match = _DROP_TRIGGER_RE.match(text)
    if match is not None:
        return TriggerTarget(
            strip_ident(match.group("schema")), strip_ident(match.group("name")) or "", True, bool(match.group("if_exists"))
        )
    return None


def index_is_expression_only(sql: str) -> bool:
    """A non-unique index over an expression (``CASE``, ``CAST``, a call).

    legacy engine uses such indexes to order columns that may hold numbers beyond int64.
    MySQL stores those columns as ``DECIMAL(65,0)``, which orders natively, and
    has no plain equivalent of an expression index. They only speed up reads, so
    a missing one is not an error; a UNIQUE one enforces a rule and is never
    skipped.
    """
    text = str(sql)
    match = _CREATE_INDEX_RE.match(text)
    if match is None or re.match(r"^\s*CREATE\s+UNIQUE\b", text, re.IGNORECASE):
        return False
    start = text.find("(", match.start("name"))
    if start < 0:
        return False
    depth = 0
    end = -1
    for position in range(start, len(text)):
        char = text[position]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                end = position
                break
    if end < 0:
        return False
    inner = text[start + 1:end]
    parts: list[str] = []
    depth = 0
    last = 0
    for position, char in enumerate(inner):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(inner[last:position])
            last = position + 1
    parts.append(inner[last:])
    return any(not _PLAIN_INDEX_COLUMN_RE.match(part.strip()) for part in parts if part.strip())


def rewrite_master_catalog(sql: str, current_schema: str, schema_of_alias) -> str:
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
            text = _CATALOG_NAME_RE.sub(replacement, text)
            # ``sql`` (the DDL text column) is a reserved word in MySQL 8.0;
            # the caller's own ``SELECT sql FROM sqlite_master`` needs quoting.
            text = _BARE_SQL_COLUMN_RE.sub("`sql`", text)
        out.append(text)
    return "".join(out)


def catalog_table_target(sql: str) -> bool:
    """True when the statement reads ``sqlite_master`` in code (not in a literal)."""
    from .dialect import sql_segments

    return any(is_code and "sqlite_master" in text.lower() for is_code, text in sql_segments(str(sql)))


__all__ = [
    "ColumnTarget",
    "IndexTarget",
    "TableInfo",
    "TableTarget",
    "TriggerTarget",
    "alter_add",
    "create_index",
    "create_table",
    "index_pragma",
    "index_pragma_sql",
    "index_is_expression_only",
    "is_ddl",
    "pragma_setting",
    "rewrite_master_catalog",
    "catalog_table_target",
    "strip_ident",
    "table_info",
    "table_info_sql",
    "trigger_statement",
]
