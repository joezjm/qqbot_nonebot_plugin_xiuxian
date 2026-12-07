"""S3/S4: Merge SQLite definitions and emit MySQL DDL.

Turns ``_build/ddl.json`` + ``_build/docs.json`` into the ``*.sql`` files and
``review.md`` under ``docs-bk/database-info/mysql-db/``.

Pipeline
--------
1. Parse every ``CREATE TABLE`` / ``ALTER TABLE ... ADD COLUMN`` into a
   ``Table`` model (columns, primary key, uniques, checks, foreign keys).
2. Merge all definitions of the same table: later migration versions win,
   columns are unioned, conflicts are recorded for ``review.md``.
3. Resolve the owning schema (explicit prefix, then version allow-lists).
4. Convert SQLite types to MySQL, sized for index participation.
5. Emit one file per schema plus indexes, triggers, verification and review.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

BASE = Path(__file__).resolve().parents[1]
BUILD = BASE / "_build"
OUT = BASE

SCHEMA_ORDER = [
    "game_data",
    "player_data",
    "trade_data",
    "impart_data",
    "message_data",
    "legacy_activity",
]

# Schemas that belong to the normal import flow.
IMPORT_SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")

SCHEMA_TITLE = {
    "game_data": ("game_data", "xiuxian.db", "主游戏库：玩家主表、宗门、背包、副本、战斗、经济、活动回执"),
    "player_data": ("player_data", "player.db", "玩家个人数据：竞技场、塔、统计宽表、传承、命途"),
    "trade_data": ("trade_data", "trade.db", "交易：鬼市账户、挂单、成交、拍卖"),
    "impart_data": ("impart_data", "xiuxian_impart.db", "传承/虚神界：传承主表与传承卡"),
    "message_data": ("message_data", "message.db", "消息归档与昵称"),
    "legacy_activity": ("legacy_activity", "activity/activity.db（旧活动库，运行时迁移来源）",
                         "旧活动库：仅存在于历史目录，已被迁移流程读取并导入主库，默认不创建"),
}

# ATTACH aliases are *not* extra databases:
#   guishi_trade / legacy_trade -> attached trade.db under another name
#   activity                   -> the legacy activity/activity.db file
PREFIX_TO_SCHEMA = {
    "player_data": "player_data",
    "game_data": "game_data",
    "trade_data": "trade_data",
    "impart_data": "impart_data",
    "message_data": "message_data",
    "activity": "legacy_activity",
    "guishi_trade": "trade_data",
    "legacy_trade": "trade_data",
}

ALLOW_KEY_TO_SCHEMA = {
    "player_database": "player_data",
    "trade_database": "trade_data",
    "impart_database": "impart_data",
    "message_database": "message_data",
}

INT_TYPES = {"INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT", "MEDIUMINT"}


def _load_overflow_fields() -> frozenset[str]:
    """Names of the numeric fields that can exceed int64 (``core/numeric.py``).

    SQLite stores such a value as TEXT in an INTEGER column; on MySQL the
    column itself must be wide enough, so these names get ``DECIMAL(65,0)``.
    Read from the source of truth rather than copied.
    """
    import importlib.util

    path = BASE.parents[2] / "nonebot_plugin_xiuxian_2" / "core" / "numeric.py"
    spec = importlib.util.spec_from_file_location("_xiuxian_numeric_for_ddl", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return frozenset(name.lower() for name in module.OVERFLOW_NUM_FIELDS)


OVERFLOW_INT_FIELDS = _load_overflow_fields()

# The hidden row-identity column added to tables whose SQLite ``rowid`` has no
# integer primary key to stand for it.
ROWID_COLUMN = "rowid"
FLOAT_TYPES = {"REAL", "FLOAT", "DOUBLE", "DOUBLE PRECISION"}
TEXT_TYPES = {"TEXT", "CLOB", "VARCHAR", "CHAR", "NVARCHAR", "NCHAR"}
BLOB_TYPES = {"BLOB", "BYTEA", "BINARY", "VARBINARY"}
TIME_TYPES = {"TIMESTAMP", "DATETIME", "DATE", "TIME"}
NUM_TYPES = {"NUMERIC", "DECIMAL"}

CONSTRAINT_STARTS = (
    "PRIMARY KEY",
    "UNIQUE",
    "CHECK",
    "CONSTRAINT",
    "FOREIGN KEY",
)

# Tokens that can never be a column name; hitting one means the regex fell
# through to an unresolved placeholder such as ``ADD COLUMN {m} INTEGER``.
RESERVED_COLUMNS = {
    "COLUMN",
    "CONSTRAINT",
    "PRIMARY",
    "UNIQUE",
    "CHECK",
    "FOREIGN",
    "REFERENCES",
    "ADD",
    "ALTER",
    "TABLE",
    "INDEX",
}

INDEX_COLUMN_LIMIT = 191

# Columns whose SQLite values are known to exceed int64 (see core/numeric.py).
OVERFLOW_HINTS = (
    "stone",
    "money",
    "coin",
    "credit",
    "exp",
    "power",
    "score",
    "num",
    "amount",
    "value",
)

JSON_HINTS = ("payload", "request_json", "result_json")

# Documentation cells sometimes carry the migration id (``base.005``) instead
# of a description; those must not become field comments.
MIGRATION_NOTE_RE = re.compile(
    r"^(?:legacy\.)?[a-z_]+\.\d{3}\b", re.IGNORECASE
)


@dataclass
class Column:
    name: str
    type_sql: str
    not_null: bool = False
    primary_key: bool = False
    unique: bool = False
    autoincrement: bool = False
    default: str | None = None
    check: str | None = None
    comment: str = ""
    comment_source: str = "todo"  # docs | auto | todo
    origin: str = ""


@dataclass
class Table:
    name: str
    schema: str = ""
    columns: dict[str, Column] = field(default_factory=dict)
    primary_key: list[str] = field(default_factory=list)
    uniques: list[tuple[str, ...]] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    foreign_keys: list[str] = field(default_factory=list)
    definitions: list[dict[str, Any]] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    purpose: str = ""
    origin: str = ""
    # What stands in for SQLite's implicit ``rowid``: the name of the integer
    # primary key it aliases there, or ``ROWID_COLUMN`` for a hidden column added
    # on MySQL. ``None`` until decided.
    row_identity: str | None = None

    def add_column(self, column: Column) -> None:
        existing = self.columns.get(column.name)
        if existing is None:
            self.columns[column.name] = column
            return
        # Later definition wins for type/constraints; keep the stricter NOT NULL.
        if _rank(column.type_sql) > _rank(existing.type_sql):
            self.conflicts.append(
                f"列 `{column.name}` 类型冲突：{existing.type_sql} → {column.type_sql}（取更宽）"
            )
            column.not_null = column.not_null or existing.not_null
            column.primary_key = column.primary_key or existing.primary_key
            column.unique = column.unique or existing.unique
            column.default = column.default if column.default is not None else existing.default
            self.columns[column.name] = column
        else:
            existing.not_null = existing.not_null or column.not_null
            existing.primary_key = existing.primary_key or column.primary_key
            existing.unique = existing.unique or column.unique
            existing.autoincrement = existing.autoincrement or column.autoincrement
            if column.default is not None:
                existing.default = column.default
            if column.check and not existing.check:
                existing.check = column.check
        if not self.columns[column.name].comment:
            self.columns[column.name].comment = column.comment
            self.columns[column.name].comment_source = column.comment_source


def _rank(type_sql: str) -> int:
    """Merge priority when two definitions disagree.

    A precise temporal type must beat the generic ``TEXT`` that compatibility
    layers use for the same column, otherwise ``TIMESTAMP`` degrades into a
    ``TEXT`` column with a ``CURRENT_TIMESTAMP`` default (invalid in MySQL).
    """
    upper = type_sql.upper()
    if any(upper.startswith(t) for t in TIME_TYPES):
        return 5
    if any(upper.startswith(t) for t in NUM_TYPES):
        return 4
    if any(upper.startswith(t) for t in TEXT_TYPES):
        return 3
    if any(upper.startswith(t) for t in FLOAT_TYPES):
        return 2
    if any(upper.startswith(t) for t in INT_TYPES):
        return 1
    return 0


# ---------------------------------------------------------------------------
# SQL parsing helpers
# ---------------------------------------------------------------------------


def split_top_level(text: str, separator: str = ",") -> list[str]:
    """Split on ``separator`` ignoring parentheses, quotes and backticks."""
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    index = 0
    quote: str | None = None
    while index < len(text):
        char = text[index]
        if quote:
            current.append(char)
            if char == quote:
                if index + 1 < len(text) and text[index + 1] == quote:
                    current.append(text[index + 1])
                    index += 2
                    continue
                quote = None
            index += 1
            continue
        if char in {"'", '"', "`"}:
            quote = char
            current.append(char)
            index += 1
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        if char == separator and depth == 0:
            parts.append("".join(current).strip())
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def extract_body(sql: str) -> str | None:
    start = sql.find("(")
    if start < 0:
        return None
    end = sql.rfind(")")
    if end < start:
        return None
    return sql[start + 1 : end]


def strip_ident(token: str) -> str:
    text = token.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "`", "'", "["}:
        text = text[1:-1]
    return text.strip()


COLUMN_LINE_RE = re.compile(
    r"^(?P<name>`[^`]+`|\"[^\"]+\"|\[[^\]]+\]|[A-Za-z_][\w]*|[^\s(]+)"
    r"(?:\s+(?P<rest>.*))?$",
    re.DOTALL,
)


def parse_column(item: str, table: str, origin: str) -> Column | None:
    item = item.strip().rstrip(";").strip()
    match = COLUMN_LINE_RE.match(item)
    if not match:
        return None
    name = strip_ident(match.group("name"))
    rest = (match.group("rest") or "").strip()
    if not name or name.upper() in RESERVED_COLUMNS:
        return None
    # Unresolved f-string placeholders (``{name}``) are not real columns.
    if "{" in name or "}" in name or "%" in name:
        return None

    type_sql = ""
    remainder = rest
    type_match = re.match(
        r"^(?P<type>(?:DOUBLE\s+PRECISION|UNSIGNED\s+BIGINT|BIGINT|INTEGER|INT|TINYINT|SMALLINT|"
        r"MEDIUMINT|REAL|FLOAT|DOUBLE|NUMERIC|DECIMAL|TEXT|CLOB|VARCHAR\s*\(\s*\d+\s*\)|"
        r"CHAR\s*\(\s*\d+\s*\)|NVARCHAR\s*\(\s*\d+\s*\)|BLOB|VARBINARY|BINARY|BOOLEAN|BOOL|"
        r"TIMESTAMP|DATETIME|DATE|TIME)?)",
        remainder,
        re.IGNORECASE,
    )
    if type_match and type_match.group("type"):
        type_sql = type_match.group("type").strip()
        remainder = remainder[len(type_sql) :].strip()

    constraints = remainder
    upper = constraints.upper()

    column = Column(name=name, type_sql=type_sql or "TEXT", origin=origin)
    column.not_null = "NOT NULL" in upper
    column.primary_key = "PRIMARY KEY" in upper
    column.unique = re.search(r"\bUNIQUE\b", upper) is not None
    column.autoincrement = "AUTOINCREMENT" in upper or "AUTO_INCREMENT" in upper

    default_match = re.search(
        r"\bDEFAULT\s+(?P<value>'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|\([^)]*\)|[^\s,]+)",
        constraints,
        re.IGNORECASE,
    )
    if default_match:
        column.default = default_match.group("value").strip()

    check_match = re.search(r"\bCHECK\s*(\(.*\))\s*$", constraints, re.IGNORECASE | re.DOTALL)
    if check_match:
        column.check = check_match.group(1).strip()

    return column


def parse_create_table(statement: dict[str, Any]) -> Table | None:
    sql = statement["sql"]
    qualification = statement["table"]
    if "." in qualification:
        prefix, bare = qualification.split(".", 1)
    else:
        prefix, bare = "", qualification
    table = Table(name=bare, schema=PREFIX_TO_SCHEMA.get(prefix, ""))
    table.definitions.append(
        {
            "file": statement["file"],
            "lineno": statement["lineno"],
            "scope": statement["scope"],
            "kind": "create_table",
        }
    )

    body = extract_body(sql)
    if body is None:
        return table

    for item in split_top_level(body):
        upper = item.strip().upper()
        if not upper:
            continue
        # A table constraint, not a column that merely starts with the same
        # letters (``checksum``, ``unique_id``, ``constraint_kind``).
        if upper.startswith("PRIMARY KEY"):
            inside = re.search(r"\((.*)\)", item, re.DOTALL)
            if inside:
                columns = [
                    strip_ident(c) for c in split_top_level(inside.group(1))
                ]
                for name in columns:
                    if name and name not in table.primary_key:
                        table.primary_key.append(name)
            continue
        if re.match(r"UNIQUE\s*(\(|KEY\b|INDEX\b)", upper):
            inside = re.search(r"\((.*)\)", item, re.DOTALL)
            if inside:
                columns = tuple(
                    strip_ident(c)
                    for c in split_top_level(inside.group(1))
                    if strip_ident(c)
                )
                if columns and columns not in table.uniques:
                    table.uniques.append(columns)
            continue
        if re.match(r"CHECK\s*\(", upper):
            inside = re.search(r"\((.*)\)", item, re.DOTALL)
            if inside:
                table.checks.append("(" + inside.group(1).strip() + ")")
            continue
        if upper.startswith("FOREIGN KEY") or re.match(r"CONSTRAINT\s+\S+\s+(PRIMARY|UNIQUE|CHECK|FOREIGN)\b", upper):
            table.foreign_keys.append(item.strip())
            continue
        column = parse_column(item, bare, f"{statement['file']}:{statement['lineno']}")
        if column is not None:
            table.add_column(column)
            if column.primary_key and column.name not in table.primary_key:
                table.primary_key.append(column.name)

    return table


def parse_alter_add(statement: dict[str, Any], tables: dict[str, Table]) -> None:
    qualification = statement["table"]
    if "." in qualification:
        prefix, bare = qualification.split(".", 1)
    else:
        prefix, bare = "", qualification
    table = tables.get(bare)
    if table is None:
        table = Table(name=bare, schema=PREFIX_TO_SCHEMA.get(prefix, ""))
        tables[bare] = table
    table.definitions.append(
        {
            "file": statement["file"],
            "lineno": statement["lineno"],
            "scope": statement["scope"],
            "kind": "alter_add",
        }
    )
    match = re.search(
        r"ADD\s+(?:COLUMN\s+)?(?P<col>`[^`]+`|\"[^\"]+\"|[\w\u4e00-\u9fa5]+)\s+(?P<rest>.+)",
        statement["sql"],
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return
    column = parse_column(
        match.group("col") + " " + match.group("rest"),
        bare,
        f"{statement['file']}:{statement['lineno']}",
    )
    if column is not None:
        table.add_column(column)
        if column.primary_key and column.name not in table.primary_key:
            table.primary_key.append(column.name)


def parse_index(statement: dict[str, Any]) -> dict[str, Any] | None:
    match = re.search(
        r"CREATE\s+(?P<unique>UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"
        r"(?P<name>`[^`]+`|\"[^\"]+\"|[\w\u4e00-\u9fa5]+)\s+ON\s+"
        r"(?P<table>`[^`]+`|\"[^\"]+\"|[\w\u4e00-\u9fa5.]+)\s*\((?P<cols>[^)]*)\)",
        statement["sql"],
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return None
    qualification = strip_ident(match.group("table"))
    if "." in qualification:
        prefix, bare = qualification.split(".", 1)
    else:
        prefix, bare = "", qualification
    columns: list[str] = []
    for raw in split_top_level(match.group("cols")):
        token = raw.strip()
        token = re.sub(r"\s+(ASC|DESC)\s*$", "", token, flags=re.IGNORECASE)
        columns.append(strip_ident(token))
    return {
        "name": strip_ident(match.group("name")),
        "table": bare,
        "schema": PREFIX_TO_SCHEMA.get(prefix, ""),
        "columns": columns,
        "unique": bool(match.group("unique")),
        "file": statement["file"],
        "lineno": statement["lineno"],
    }


# ---------------------------------------------------------------------------
# Schema resolution
# ---------------------------------------------------------------------------


def version_of(scope: str, migrations: list[dict[str, str]]) -> str:
    """Map an ``apply_*`` function name to its migration version."""
    for entry in migrations:
        if entry["apply"] == scope:
            return entry["version"]
    return ""


def resolve_schema(
    table: Table,
    version: str,
    allow: dict[str, list[str]],
    excluded_game: list[str],
) -> str:
    """Explicit prefix wins, then the version allow-lists, then game_data."""
    if table.schema:
        return table.schema
    sets = {key: set(values) for key, values in allow.items()}
    if version:
        for key, schema in ALLOW_KEY_TO_SCHEMA.items():
            if version in sets.get(key, set()):
                return schema
    return "game_data"


# ---------------------------------------------------------------------------
# Type mapping
# ---------------------------------------------------------------------------


def is_json_column(name: str, type_sql: str) -> bool:
    """Only columns whose *name* states JSON are typed JSON.

    Guessing from loose words (``result``, ``state``) turned status strings
    such as ``result_status='granted'`` into JSON columns.
    """
    if not any(type_sql.upper().startswith(t) for t in TEXT_TYPES):
        return False
    lowered = name.lower()
    return lowered in JSON_HINTS or lowered.endswith(("_payload", "_request_json", "_result_json"))


def literal_default(column: "Column") -> str | None:
    """The quoted string of a literal string default, if the column has one."""
    value = column.default
    if value is None or value.upper() == "NULL" or value.startswith("("):
        return None
    if "CURRENT_TIMESTAMP" in value.upper():
        return None
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1].replace(value[0] * 2, value[0])
    # Unquoted literal such as ``DEFAULT 0``: SQLite accepted it on a TEXT
    # column; MySQL does not, so it goes through the same narrowing rule.
    if re.fullmatch(r"-?\d+(\.\d+)?", value):
        return value
    return None


def looks_like_json(text: str) -> bool:
    stripped = text.strip()
    return stripped in {"{}", "[]"} or (
        bool(stripped) and stripped[0] in "{[" and stripped[-1] in "}]"
    )


def default_target_type(column: Column) -> str | None:
    """MySQL type for a TEXT column that carries a literal default.

    TEXT/JSON columns accept only expression defaults; a status column with
    ``DEFAULT 'pending'`` really wants to be a bounded VARCHAR.
    """
    text = literal_default(column)
    if text is None:
        return None
    # A column whose default is text is a text column, whatever its name says
    # (``previous_stone_precision_state DEFAULT 'exact'`` is a status).
    # A numeric default leaves the decision to the magnitude rule.
    if is_overflow_column(column.name) and re.fullmatch(r"-?\d+(\.\d+)?", text):
        return None
    if looks_like_json(text):
        # Verbatim text, not MySQL JSON: JSON turns an integer beyond uint64
        # into a double, and the snapshots carry such amounts.
        return "LONGTEXT"
    length = max(32, min(255, len(text) * 2))
    return f"VARCHAR({length})" if len(text) <= length else None


def is_overflow_column(name: str) -> bool:
    lowered = name.lower()
    return any(hint in lowered for hint in OVERFLOW_HINTS)


def mysql_type(column: Column, indexed: bool) -> str:
    declared = column.type_sql.strip()
    upper = declared.upper()

    base = upper.split("(")[0].strip()

    if base in INT_TYPES:
        # A field that can exceed int64 must not be a BIGINT: SQLite keeps such
        # a value as text in the INTEGER column, MySQL would reject or clip it.
        if column.name.lower() in OVERFLOW_INT_FIELDS and not column.primary_key and not column.autoincrement:
            return "DECIMAL(65,0)"
        return "BIGINT"
    if base in FLOAT_TYPES:
        return "DOUBLE"
    if base in BLOB_TYPES:
        return "BLOB"
    if base in TIME_TYPES:
        return "DATETIME(6)"
    if base in NUM_TYPES:
        return "DECIMAL(65,0)"
    if base in {"BOOLEAN", "BOOL"}:
        return "TINYINT(1)"
    if base in TEXT_TYPES or not base:
        if column.name.lower() == "settlement" and not column.primary_key and not indexed:
            # Map exploration and mission settlement contain complete JSON
            # snapshots, not status words. Even an empty default must not make
            # these columns VARCHAR(32): a real snapshot is often kilobytes.
            return "LONGTEXT"
        if not column.primary_key and not indexed and default_target_type(column):
            return default_target_type(column)
        if not column.primary_key and not indexed and is_overflow_column(column.name):
            literal = literal_default(column)
            if literal is not None and re.fullmatch(r"-?\d+", literal or ""):
                # Numeric state column kept out of VARCHAR because of its
                # magnitude semantics; a DECIMAL column takes the default as is.
                return "DECIMAL(65,0)"
        if column.default and "CURRENT_TIMESTAMP" in column.default.upper():
            # TEXT cannot carry CURRENT_TIMESTAMP in MySQL; the source intent
            # is clearly a timestamp column.
            return "DATETIME(6)"
        if column.primary_key or indexed:
            return f"VARCHAR({getattr(column, 'key_len', INDEX_COLUMN_LIMIT)})"
        if is_json_column(column.name, declared):
            return "LONGTEXT"
        if column.name.lower().endswith("_precision_state"):
            # A status word ('exact', ...) kept beside a balance. Its name carries
            # the balance's name (``stone_num_precision_state``), which is not a
            # reason to store it as a number.
            return "VARCHAR(32)"
        if is_overflow_column(column.name) and not declared.upper().startswith("VARCHAR"):
            return "DECIMAL(65,0)"
        return "TEXT"
    return "TEXT"


def mysql_default(column: Column, mysql_type_sql: str) -> str | None:
    value = column.default
    if value is None:
        return None
    if value.upper() == "NULL":
        return None if column.not_null else "NULL"
    if "CURRENT_TIMESTAMP" in value.upper():
        return "CURRENT_TIMESTAMP(6)"
    text = literal_default(column)
    if text is not None:
        # Expression form, as required for TEXT/BLOB defaults.
        if text == "":
            return "('')"
        if "TEXT" in mysql_type_sql:
            return f"('{sql_comment(text)}')"
    return value


# ---------------------------------------------------------------------------
# Emission
# ---------------------------------------------------------------------------


def qi(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def sql_comment(text: str) -> str:
    """Escape a string for a MySQL COMMENT literal."""
    return text.replace("\\", "\\\\").replace("'", "''")


def column_comment(column: Column) -> str:
    text = column.comment.strip()
    if not text:
        return "[TODO] 待补充"
    if column.comment_source == "auto":
        return "[auto] " + text
    return text


check_notes: list[str] = []


def quote_check_expression(expression: str, column_names: set[str]) -> str:
    """Backtick column references inside CHECK expressions.

    ``rank`` is a reserved word since MySQL 8.0.2: ``CHECK (rank BETWEEN 1
    AND 5)`` fails to parse while ``CHECK (`rank` BETWEEN 1 AND 5)`` works.
    Identifiers already quoted, function calls and string literals are untouched.
    """
    names = sorted((n for n in column_names if n), key=len, reverse=True)
    if not names:
        return expression
    pattern = re.compile(
        r"(?<![`\w.])(?P<name>" + "|".join(re.escape(n) for n in names) + r")\b(?!\s*\()"
    )

    def replace(match: re.Match) -> str:
        return qi(match.group("name"))

    return "".join(
        match[0] if match[0][0] in "'\"`" else pattern.sub(replace, match[0])
        for match in re.finditer(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|[^'\"`]+", expression)
    )


def render_table(table: Table, indexed_columns: set[str], doc_columns: dict[str, str]) -> str:
    lines: list[str] = []
    comment_notes: list[str] = []

    # Every column the server has to index must be sized: primary key,
    # UNIQUE constraints and CREATE INDEX targets alike.
    key_columns = (
        set(indexed_columns)
        | set(table.primary_key)
        | {column for unique in table.uniques for column in unique}
        | {c.name for c in table.columns.values() if c.unique or c.primary_key}
    )
    for name in key_columns:
        if name in table.columns and not hasattr(table.columns[name], "key_len"):
            table.columns[name].key_len = min(
                INDEX_COLUMN_LIMIT, max(8, 768 // max(1, len(key_columns)))
            )

    for column in table.columns.values():
        declared = column.type_sql.upper()
        type_sql = mysql_type(column, column.name in key_columns)
        if column.primary_key:
            column.not_null = True
        if column.name in table.primary_key:
            column.not_null = True

        pieces = [qi(column.name), type_sql]
        if table.name == "xianshi_watchlist" and column.name == "goods_name":
            # SQLite's goods_name COLLATE NOCASE also applies to its composite
            # primary key: a case variant must conflict, not occupy a new slot.
            pieces.append("COLLATE utf8mb4_0900_as_ci")
        if column.autoincrement:
            pieces.append("NOT NULL")
            pieces.append("AUTO_INCREMENT")
        else:
            if column.not_null:
                pieces.append("NOT NULL")
            else:
                pieces.append("NULL")
        default = mysql_default(column, type_sql)
        if default is not None:
            pieces.append("DEFAULT " + default)
        elif column.not_null and "TEXT" not in type_sql and "BLOB" not in type_sql:
            pass

        if column.unique and not column.primary_key and column.name not in table.primary_key:
            pieces.append("UNIQUE")
        if column.check and not column.primary_key and "||" not in column.check:
            expression = column.check if column.check.startswith("(") else f"({column.check})"
            pieces.append("CHECK " + quote_check_expression(expression, set(table.columns)))

        pieces.append("COMMENT '" + sql_comment(column_comment(column)) + "'")
        lines.append("  " + " ".join(pieces))

        if declared != type_sql and declared not in {"", type_sql}:
            if type_sql.startswith("VARCHAR") and declared.startswith("TEXT"):
                comment_notes.append(
                    f"列 `{column.name}` 由 TEXT 收窄为 {type_sql}（参与索引）"
                )

    if table.row_identity == ROWID_COLUMN:
        # SQLite's implicit rowid: insertion order, addressable, and absent from
        # ``SELECT *``. An AUTO_INCREMENT column must be a key of its own.
        lines.append(
            "  " + qi(ROWID_COLUMN)
            + " BIGINT NOT NULL AUTO_INCREMENT INVISIBLE COMMENT '行序号（对应 SQLite 隐式 rowid：按插入先后递增，SELECT * 不返回）'"
        )
    if table.primary_key:
        lines.append(
            "  PRIMARY KEY (" + ", ".join(qi(c) for c in table.primary_key) + ")"
        )
    if table.row_identity == ROWID_COLUMN:
        if not table.primary_key:
            # No business key: the row identity is the primary key.
            lines.append("  PRIMARY KEY (" + qi(ROWID_COLUMN) + ")")
        else:
            lines.append("  UNIQUE KEY " + qi("uk_rowid") + " (" + qi(ROWID_COLUMN) + ")")
    for unique in table.uniques:
        lines.append(
            "  UNIQUE KEY " + qi("uk_" + "_".join(unique)[:60]) + " ("
            + ", ".join(qi(c) for c in unique) + ")"
        )
    # A CHECK that uses SQLite string concatenation (``||``) has no automatic
    # MySQL equivalent; it is left out and listed for review instead of being
    # emitted in a form that changes its meaning.
    for check in table.checks:
        if "||" in check:
            comment_notes.append(f"表级 CHECK 含 `||`，未生成，需人工改写：{check}")
            continue
        lines.append("  CHECK " + quote_check_expression(check, set(table.columns)))
    for column in table.columns.values():
        if column.check and "||" in column.check:
            comment_notes.append(f"列 `{column.name}` 的 CHECK 含 `||`，未生成，需人工改写：{column.check}")
    check_notes.extend(comment_notes)

    purpose = table.purpose or f"[TODO] {table.name} 用途待补充"
    prefix_comment = ""
    if not table.purpose:
        prefix_comment = "[auto] "
    body = ",\n".join(lines)
    ddl = (
        f"CREATE TABLE IF NOT EXISTS {qi(table.name.lower())} (\n{body}\n) "
        f"ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin "
        f"COMMENT='{sql_comment(prefix_comment + purpose)}';"
    )
    return ddl


def schema_header(schema: str) -> str:
    name, source, purpose = SCHEMA_TITLE[schema]
    return (
        "-- " + "=" * 74 + "\n"
        f"-- schema: {name}    来源: {source}\n"
        f"-- 用途: {purpose}\n"
        "-- " + "=" * 74 + "\n"
        "SET NAMES utf8mb4;\n"
        "SET FOREIGN_KEY_CHECKS = 0;\n"
        f"CREATE DATABASE IF NOT EXISTS {qi(name)} "
        "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;\n"
        f"USE {qi(name)};\n"
    )


def auto_column_comment(column: Column) -> tuple[str, str]:
    """Rule-based comment for columns the documents do not describe."""
    name = column.name
    lowered = name.lower()
    rules: list[tuple[tuple[str, ...], str]] = [
        (("operation_id",), "操作幂等键，重复提交返回同一回执"),
        (("user_id",), "玩家 QQ 号"),
        (("group_id",), "群号"),
        (("created_at", "create_time"), "创建时间"),
        (("updated_at", "update_time"), "最后更新时间"),
        (("payload",), "请求快照（JSON）"),
        (("result_json", "result"), "业务结果快照（JSON）"),
        (("snapshot",), "状态快照（JSON）"),
        (("status",), "状态机当前状态"),
        (("amount",), "数量/金额"),
        (("stone",), "灵石数量"),
        (("exp",), "经验值"),
        (("level",), "等级"),
    ]
    for keys, text in rules:
        if any(lowered == key or lowered.endswith("_" + key) for key in keys):
            return text, "auto"
    if lowered == "id":
        return "主键", "auto"
    if lowered.endswith("_id"):
        return f"{name[:-3]} 标识", "auto"
    if lowered.startswith("is_") or lowered.startswith("has_"):
        return "布尔标记", "auto"
    if lowered.endswith("_count") or lowered == "count":
        return "计数", "auto"
    if re.search(r"[\u4e00-\u9fa5]", name):
        return name, "auto"
    notes = []
    if column.not_null:
        notes.append("NOT NULL")
    if column.primary_key:
        notes.append("主键")
    suffix = f"（{', '.join(notes)}）" if notes else ""
    return f"{name}{suffix}", "auto"


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

# platform.001 runs in every database, so these tables exist once per schema.
PLATFORM_TABLES = (
    "operation_ledger",
    "operation_audit",
    "domain_outbox",
    "schema_migrations",
)
PLATFORM_SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build() -> dict[str, Any]:
    ddl = load_json(BUILD / "ddl.json")
    docs = load_json(BUILD / "docs.json")

    statements = ddl["statements"]
    migrations = ddl["migrations"]
    allow = ddl["allow_lists"]
    excluded = ddl["excluded_game"]
    doc_tables: dict[str, dict[str, str]] = docs["tables"]
    doc_columns: dict[str, dict[str, str]] = docs["columns"]

    create_statements = [s for s in statements if s["kind"] == "create_table"]
    alter_statements = [s for s in statements if s["kind"] == "alter_add"]
    index_statements = [s for s in statements if s["kind"] == "create_index"]
    trigger_statements = [s for s in statements if s["kind"] == "create_trigger"]

    # Pass 1: named tables, schema resolved per definition.
    #
    # A table written both as ``player_data.boss`` and as plain ``boss`` is the
    # *same* physical table referenced with and without the ATTACH alias. The
    # explicit prefix wins for every definition of that name, otherwise the two
    # spellings would create two tables in different schemas.
    explicit: dict[str, str] = {}
    for statement in create_statements:
        qualification = statement["table"]
        if "." in qualification:
            prefix, bare = qualification.split(".", 1)
            schema = PREFIX_TO_SCHEMA.get(prefix)
            if schema:
                explicit.setdefault(bare, schema)

    merged: dict[tuple[str, str], Table] = {}

    # A table belongs to the database of any migration that creates it. Plain
    # ``training`` in the compatibility layer and ``training`` created by a
    # player-db migration are the same physical table: the compatibility copy
    # runs inside a transaction whose ATTACH target is that database. A table
    # with no whitelisted migration is a game_db table.
    allow_sets = {key: set(values) for key, values in allow.items()}
    whitelisted: dict[str, str] = {}
    ownership_conflicts: list[str] = []
    for statement in create_statements:
        version = version_of(statement["scope"], migrations)
        if not version:
            continue
        for key, schema in ALLOW_KEY_TO_SCHEMA.items():
            if version in allow_sets.get(key, set()):
                bare = statement["table"].split(".", 1)[-1]
                previous = whitelisted.get(bare)
                if previous and previous != schema:
                    ownership_conflicts.append(f"{bare}: {previous} / {schema}")
                else:
                    whitelisted.setdefault(bare, schema)
                break
    # An explicit prefix (``player_data.boss``) is the strongest evidence.
    owner: dict[str, str] = {**whitelisted, **explicit}

    def sort_key(item: dict[str, Any]) -> tuple[str, int, str]:
        version = version_of(item["scope"], migrations)
        domain, _, seq = version.partition(".")
        try:
            number = int(seq)
        except ValueError:
            number = 0
        return (domain, number, item["file"])

    for statement in sorted(create_statements, key=sort_key):
        table = parse_create_table(statement)
        if table is None:
            continue
        version = version_of(statement["scope"], migrations)
        table.schema = owner.get(table.name) or resolve_schema(table, version, allow, excluded)
        owner.setdefault(table.name, table.schema)
        key = (table.schema, table.name)
        if key not in merged:
            merged[key] = table
        else:
            target = merged[key]
            target.definitions.extend(table.definitions)
            for column in table.columns.values():
                target.add_column(column)
            for name in table.primary_key:
                if name not in target.primary_key:
                    target.primary_key.append(name)
            for unique in table.uniques:
                if unique not in target.uniques:
                    target.uniques.append(unique)
            for check in table.checks:
                if check not in target.checks:
                    target.checks.append(check)
            for fk in table.foreign_keys:
                if fk not in target.foreign_keys:
                    target.foreign_keys.append(fk)

    # SQLite table names are case-insensitive; MySQL on Linux is not. Collapse
    # case variants (``BuffInfo`` / ``buffinfo``) into the spelling that has the
    # most definitions, otherwise two tables appear and 18 call sites break.
    variants: dict[tuple[str, str], dict[str, Table]] = {}
    for (schema, name), table in merged.items():
        variants.setdefault((schema, name.lower()), {})[name] = table
    collapsed: dict[tuple[str, str], Table] = {}
    for key, group in variants.items():
        if len(group) == 1:
            collapsed[key] = next(iter(group.values()))
            continue
        ordered = sorted(group.items(), key=lambda kv: -len(kv[1].definitions))
        canonical_name, target = ordered[0]
        for other_name, other in ordered[1:]:
            target.definitions.extend(other.definitions)
            for column in other.columns.values():
                target.add_column(column)
            for name in other.primary_key:
                if name not in target.primary_key:
                    target.primary_key.append(name)
            for unique in other.uniques:
                if unique not in target.uniques:
                    target.uniques.append(unique)
            target.conflicts.append(
                f"表名大小写变体 `{other_name}` 已并入 `{canonical_name}`"
                "（SQLite 大小写不敏感，MySQL on Linux 敏感）"
            )
        collapsed[(key[0], target.name)] = target
    merged = collapsed

    # Case-insensitive lookup helper: ALTER/INDEX statements may spell a table
    # differently from the canonical CREATE.
    def find_table(schema: str, name: str) -> Table | None:
        direct = merged.get((schema, name))
        if direct is not None:
            return direct
        lowered = name.lower()
        for (candidate_schema, candidate_name), table in merged.items():
            if candidate_schema == schema and candidate_name.lower() == lowered:
                return table
        return None

    # Pass 2: ALTER ADD COLUMN. Attach to the single existing schema if the
    # table name is unambiguous; otherwise fall back to the version rule.
    by_name: dict[str, list[str]] = {}
    by_name_lower: dict[str, str] = {}
    for schema, name in merged:
        by_name.setdefault(name, []).append(schema)
        by_name_lower.setdefault(name.lower(), name)

    for statement in alter_statements:
        qualification = statement["table"]
        if "." in qualification:
            prefix, bare = qualification.split(".", 1)
        else:
            prefix, bare = "", qualification
        if "{" in bare:
            continue
        bare = by_name_lower.get(bare.lower(), bare)
        candidates = by_name.get(bare, [])
        if prefix:
            schema = PREFIX_TO_SCHEMA.get(prefix, "game_data")
        elif bare in owner:
            schema = owner[bare]
        elif len(set(candidates)) == 1:
            schema = candidates[0]
        else:
            version = version_of(statement["scope"], migrations)
            probe = Table(name=bare)
            schema = resolve_schema(probe, version, allow, excluded)

        target = find_table(schema, bare)
        if target is None:
            # ALTER for a table whose CREATE was not captured: keep it so the
            # column is not silently lost, and flag it in review.md.
            target = Table(name=bare, schema=schema)
            merged[(schema, bare)] = target
            by_name.setdefault(bare, []).append(schema)
        parse_alter_add(statement, {bare: target})

    # Pass 2.5: the five legacy core tables get their remaining columns from
    # ``XiuConfig().sql_*`` at runtime. Those lists are literals, so the final
    # shape is statically known — without this the core tables come out
    # truncated (``user_xiuxian`` would miss ``hp``/``mp``/``user_stamina``).
    config_path = BUILD / "config_columns.json"
    if config_path.exists():
        config = load_json(config_path)
        for table_name, columns_def in config.get("tables", {}).items():
            target = find_table("game_data", table_name)
            if target is None:
                continue
            for entry in columns_def:
                if entry["name"] in target.columns:
                    continue
                column = parse_column(
                    f'{entry["name"]} {entry["definition"]}',
                    table_name,
                    "infrastructure/config/main.py",
                )
                if column is not None:
                    target.add_column(column)

    # Pass 2.6: primary-key corrections verified against the source.
    #
    # SQLite's ``INTEGER PRIMARY KEY`` assigns a number when the id is omitted
    # even without AUTOINCREMENT; a plain MySQL BIGINT PRIMARY KEY does not.
    #   user_xiuxian / buffinfo: INSERT omits id (game_storage.py).
    #   sects: INSERT omits sect_id, then reads it back by owner+name.
    # xiuxian_impart: the merged PRIMARY KEY (NO, id) is an artefact; the code
    # never writes NO/id and relies on user_id with INSERT OR IGNORE.
    AUTO_INCREMENT_KEYS = {
        ("game_data", "user_xiuxian"): "id",
        ("game_data", "buffinfo"): "id",
        ("game_data", "sects"): "sect_id",
    }
    pk_fixes: list[str] = []
    for (schema, name), key in AUTO_INCREMENT_KEYS.items():
        target = find_table(schema, name)
        if target is None or key not in target.columns:
            pk_fixes.append(f"未找到 {schema}.{name}.{key}，自增未补")
            continue
        target.columns[key].autoincrement = True
        pk_fixes.append(f"{schema}.{name}.{key} 补 AUTO_INCREMENT")
    impart = find_table("impart_data", "xiuxian_impart")
    if impart is not None and "user_id" in impart.columns:
        impart.primary_key = ["user_id"]
        for legacy_column in impart.columns.values():
            legacy_column.primary_key = False
        impart.columns["user_id"].not_null = True
        impart.columns["user_id"].primary_key = True
        impart.columns["user_id"].default = None
        # INSERT never supplies NO/id; keep the columns but let them be omitted.
        for legacy in ("NO", "id"):
            if legacy in impart.columns:
                impart.columns[legacy].not_null = False
                impart.columns[legacy].unique = False
        impart.uniques = [u for u in impart.uniques if tuple(u) != ("user_id",)]
        impart.conflicts.append("主键由合并产物 (NO, id) 改为 user_id（按源码读写方式）")
        pk_fixes.append("impart_data.xiuxian_impart 主键改为 user_id")

    # The migration runner records a checksum for every applied version.
    for schema in PLATFORM_SCHEMAS:
        marker = find_table(schema, "schema_migrations")
        if marker is not None and "checksum" not in marker.columns:
            marker.add_column(Column(name="checksum", type_sql="VARCHAR(64)", origin="migrations.py"))
            marker.columns["checksum"].comment = "已应用迁移版本的校验和"
            marker.columns["checksum"].comment_source = "docs"

    # Pass 3: platform tables exist in every database.
    for name in PLATFORM_TABLES:
        source = merged.get(("game_data", name))
        if source is None:
            continue
        for schema in PLATFORM_SCHEMAS:
            key = (schema, name)
            if key in merged:
                continue
            clone = Table(
                name=name,
                schema=schema,
                columns={k: Column(**vars(v)) for k, v in source.columns.items()},
                primary_key=list(source.primary_key),
                uniques=list(source.uniques),
                checks=list(source.checks),
                foreign_keys=list(source.foreign_keys),
                definitions=list(source.definitions),
                purpose=source.purpose,
            )
            merged[key] = clone

    # Pass 3.5: complete the result with what the application really builds.
    #
    # Static extraction cannot see SQL assembled at run time, and it gives every
    # table name a single owner although several tables are created in more than
    # one of the five databases. ``observe.py`` records the real layout from a
    # SQLite start-up; whatever it shows that is missing here is added, never
    # removed or overwritten.
    observed_tables: list[str] = []
    observed_columns: list[str] = []
    observed_indexes: list[dict[str, Any]] = []
    observed_triggers: list[tuple[str, str, str]] = []
    observed_path = BUILD / "observed.json"
    if observed_path.exists():
        observed = load_json(observed_path)["schemas"]
        for schema in PLATFORM_SCHEMAS:
            entry = observed.get(schema, {})
            for item in entry.get("triggers", []):
                observed_triggers.append((schema, item["name"], item["sql"]))
            for name, info in sorted(entry.get("tables", {}).items()):
                if not info.get("sql"):
                    continue
                seen = parse_create_table(
                    {"sql": info["sql"], "table": name, "file": "observed:sqlite-startup", "lineno": 0, "scope": ""}
                )
                if seen is None:
                    continue
                target = find_table(schema, name)
                if target is None:
                    seen.schema = schema
                    merged[(schema, name)] = seen
                    owner.setdefault(name, schema)
                    observed_tables.append(f"{schema}.{name}")
                    continue
                if not target.columns and seen.columns:
                    # a table the static pass found only by name
                    target.primary_key = list(seen.primary_key)
                    target.uniques = list(seen.uniques)
                    target.checks = list(seen.checks)
                    target.foreign_keys = list(seen.foreign_keys)
                for column in seen.columns.values():
                    if column.name not in target.columns:
                        target.add_column(column)
                        observed_columns.append(f"{schema}.{target.name}.{column.name}")
            for item in entry.get("indexes", []):
                index = parse_index({"sql": item["sql"], "file": "observed:sqlite-startup", "lineno": 0})
                if index is not None:
                    index["schema"] = schema
                    observed_indexes.append(index)

    # CLI health reads a temporary catalog, but imports also construct the
    # legacy TradeDataManager using the process default data path. Capture its
    # _check_data CREATE TABLE literals with their actual owner, trade_data;
    # otherwise imports fail before the CLI gets to run any migration.
    storage_path = BASE.parents[2] / "nonebot_plugin_xiuxian_2" / "infrastructure" / "database" / "game_storage.py"
    storage_tree = ast.parse(storage_path.read_text(encoding="utf-8"))
    for node in storage_tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != "TradeDataManager":
            continue
        for method in node.body:
            if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) or method.name != "_check_data":
                continue
            for call in ast.walk(method):
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                        and call.func.attr == "execute" and call.args and isinstance(call.args[0], ast.Constant)
                        and isinstance(call.args[0].value, str)):
                    continue
                statement_sql = call.args[0].value
                match = re.match(r"\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"]?(\w+)",
                                 statement_sql, re.IGNORECASE)
                if not match:
                    continue
                statement = {"sql": statement_sql, "table": match.group(1), "file": str(storage_path),
                             "lineno": call.lineno, "scope": "TradeDataManager._check_data"}
                candidate = parse_create_table(statement)
                if candidate is None:
                    continue
                target = find_table("trade_data", candidate.name)
                if target is None:
                    candidate.schema = "trade_data"
                    merged[("trade_data", candidate.name)] = candidate
                    observed_tables.append(f"trade_data.{candidate.name}")
                else:
                    for column in candidate.columns.values():
                        if column.name not in target.columns:
                            target.add_column(column)
                            observed_columns.append(f"trade_data.{candidate.name}.{column.name}")

    # Pet assets are intentionally created on first pet access by a non-
    # versioned legacy helper. They are not present in the CLI health snapshot,
    # but MySQL must pre-install them before transactional gameplay begins.
    pet_meta = parse_create_table({
        "sql": ("CREATE TABLE player_pet (user_id TEXT PRIMARY KEY, active_uid TEXT, "
                "egg_pity_count TEXT, egg_pity_no_mythic_count TEXT, travel TEXT, "
                "active TEXT, bag TEXT)"),
        "table": "player_pet", "file": "features/pet/storage.py", "lineno": 333, "scope": "_ensure_pet_storage",
    })
    pet_items = parse_create_table({
        "sql": ("CREATE TABLE player_pet_item (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, "
                "uid TEXT NOT NULL, is_active INTEGER DEFAULT 0, pet_id TEXT DEFAULT NULL, "
                "stars INTEGER DEFAULT 1, exp INTEGER DEFAULT 0, total_exp INTEGER DEFAULT 0, "
                "skill_id TEXT DEFAULT NULL, created_at INTEGER DEFAULT 0, updated_at INTEGER DEFAULT 0)"),
        "table": "player_pet_item", "file": "features/pet/storage.py", "lineno": 340, "scope": "_ensure_pet_storage",
    })
    for pet_table in (pet_meta, pet_items):
        if ("player_data", pet_table.name) not in merged:
            pet_table.schema = "player_data"
            merged[("player_data", pet_table.name)] = pet_table
            observed_tables.append(f"player_data.{pet_table.name}")
    for name, columns, unique in (
        ("idx_player_pet_item_user_uid", ("user_id", "uid"), True),
        ("idx_player_pet_item_user_active", ("user_id", "is_active"), False),
    ):
        observed_indexes.append({"name": name, "schema": "player_data", "table": "player_pet_item",
                                 "columns": list(columns), "unique": unique, "file": "features/pet/storage.py", "lineno": 376})

    # Reincarnation memory is another legacy on-demand table, created only by
    # the first settlement via _set_player_fields. The MySQL transaction cannot
    # run CREATE TABLE/ALTER TABLE, so provision all fields before gameplay.
    memory_table = parse_create_table({
        "sql": (
            "CREATE TABLE reincarnation_memory (user_id TEXT PRIMARY KEY, "
            "main_buff INTEGER, sub_buff INTEGER, sec_buff INTEGER, "
            "effect1_buff INTEGER, effect2_buff INTEGER, memory_level TEXT, "
            "retrieved_main INTEGER, retrieved_sub INTEGER, retrieved_sec INTEGER, "
            "retrieved_effect1 INTEGER, retrieved_effect2 INTEGER)"
        ),
        "table": "reincarnation_memory", "file": "features/lunhui/transaction_service.py",
        "lineno": 487, "scope": "_set_player_fields",
    })
    if ("player_data", memory_table.name) not in merged:
        memory_table.schema = "player_data"
        merged[("player_data", memory_table.name)] = memory_table
        observed_tables.append("player_data.reincarnation_memory")

    # These fields are created on first access via ALTER TABLE, not by a
    # versioned start-up migration. MySQL cannot run DDL inside the request's
    # transaction; preinstall the exact shapes expected by those callers.
    runtime_fields = {
        "statistics": {name: "INTEGER" for name in (
            "自废修为次数", "轮回次数", "普通轮回次数", "无限轮回次数",
            "回忆前世次数", "回忆前世主功法", "回忆前世辅修",
            "回忆前世神通", "回忆前世身法", "回忆前世瞳术",
        )},  # LunhuiRecallService / LunhuiSettlementService / CultivationResetService
        "mix_elixir_info": {name: "TEXT" for name in (
            "收取时间", "收取等级", "灵田数量", "药材速度", "灵田傀儡", "丹药控火",
            "丹药耐药性", "炼丹记录", "炼丹经验",
        )},  # BlessedSpotService.MIX_DEFAULTS
        "natal_treasure": {
            "form": "INTEGER", "name": "TEXT", "level": "INTEGER",
            "exp": "INTEGER", "max_exp": "INTEGER",
            **{f"effect{slot}_{kind}": data_type
               for slot in range(1, 4)
               for kind, data_type in (("type", "INTEGER"), ("base_value", "REAL"), ("level", "INTEGER"))},
            **{name: "INTEGER" for name in (
                "fate_revive_count", "immortal_revive_count", "invincible_gain_count",
                "nirvana_revive_count", "soul_return_revive_count", "charge_status",
            )},
            "soul_summon_count": "TEXT", "enlightenment_count": "TEXT",
        },  # natal_data._ensure_record + NatalTrainingService.train
        "mentor": {"mentor_cd_until": "TEXT", "apprentice_cd_until": "TEXT"},
    }
    for table_name, fields in runtime_fields.items():
        table = find_table("player_data", table_name)
        if table is None:
            raise ValueError(f"player_data.{table_name} must be extracted before adding runtime fields")
        for name, data_type in fields.items():
            if name not in table.columns:
                table.add_column(Column(name=name, type_sql=data_type, origin="runtime:first-access"))
                observed_columns.append(f"player_data.{table_name}.{name}")

    # Pass 4: documentation comments.
    for (schema, name), table in merged.items():
        info = doc_tables.get(name, {})
        if info.get("purpose"):
            table.purpose = info["purpose"]
        if info.get("origin") and not table.origin:
            table.origin = info["origin"]
        described = doc_columns.get(name, {})
        for column in table.columns.values():
            note = described.get(column.name, "")
            if note and not MIGRATION_NOTE_RE.match(note):
                column.comment = note
                column.comment_source = "docs"
            elif not column.comment:
                column.comment, column.comment_source = auto_column_comment(column)

    # Pass 5: indexes.
    indexes: list[dict[str, Any]] = []
    for statement in index_statements:
        index = parse_index(statement)
        if index is None or "{" in index["table"]:
            continue
        index["table"] = by_name_lower.get(index["table"].lower(), index["table"])
        candidates = by_name.get(index["table"], [])
        if index["schema"]:
            pass
        elif index["table"] in owner:
            index["schema"] = owner[index["table"]]
        elif len(set(candidates)) == 1:
            index["schema"] = candidates[0]
        else:
            version = version_of(statement["scope"], migrations)
            index["schema"] = resolve_schema(Table(name=index["table"]), version, allow, excluded)
        indexes.append(index)

    # Indexes the application builds that the static pass did not place in that
    # database (the same table can live in several of them).
    present = {(i["schema"], i["table"].lower(), i["name"].lower()) for i in indexes}
    for index in observed_indexes:
        index["table"] = by_name_lower.get(index["table"].lower(), index["table"])
        marker = (index["schema"], index["table"].lower(), index["name"].lower())
        if marker not in present:
            present.add(marker)
            indexes.append(index)

    # Pass 3.7: what stands in for SQLite's implicit ``rowid``.
    #
    # The application orders by ``rowid`` to mean "inserted first" and addresses
    # a row by it (``WHERE rowid=?``, ``MIN(rowid) ... GROUP BY``). A business key
    # does not order that way, so each table gets a real row identity:
    #   * a single ``INTEGER PRIMARY KEY`` column in SQLite: ``rowid`` *is* that
    #     column, so the existing primary key is the identity (nothing is added);
    #   * every other table: a hidden ``rowid BIGINT AUTO_INCREMENT INVISIBLE``
    #     with a unique key. INVISIBLE keeps ``SELECT *`` and ``INSERT`` without a
    #     column list exactly as they are.
    row_identity_notes: list[str] = []
    seen_layout = load_json(BUILD / "observed.json")["schemas"] if (BUILD / "observed.json").exists() else {}
    for (schema, name), table in sorted(merged.items()):
        existing = next((c for c in table.columns if c.lower() == "rowid"), None)
        if existing is not None:
            table.row_identity = existing
            row_identity_notes.append(f"{schema}.{table.name}: 已有名为 rowid 的列，未加隐藏列")
            continue
        table.row_identity = ROWID_COLUMN
        sqlite_sql = seen_layout.get(schema, {}).get("tables", {}).get(name, {}).get("sql", "")
        if sqlite_sql:
            alias = re.search(r"[\"`\[]?(\w+)[\"`\]]?\s+INTEGER\s+PRIMARY\s+KEY\b", sqlite_sql, re.IGNORECASE)
        else:
            # Not created at start-up: judge from the extracted definition.
            alias = None
            integer_keys = [c for c in table.columns.values() if c.primary_key and c.type_sql.upper().startswith("INT")]
            if len(table.primary_key) == 1 and integer_keys and integer_keys[0].name == table.primary_key[0]:
                table.row_identity = integer_keys[0].name
        if alias is not None and alias.group(1) in table.columns:
            table.row_identity = alias.group(1)
        if name == "xiuxian_impart" and table.row_identity == "id":
            # SQLite id INTEGER PRIMARY KEY *is* rowid and fills itself on
            # inserts. Keep that behaviour even though the MySQL impart schema
            # has a separate user_id primary key for its active state.
            identity = table.columns["id"]
            identity.not_null = True
            identity.autoincrement = True
            if "id" not in table.primary_key and ("id",) not in table.uniques:
                table.uniques.append(("id",))

    index_columns: dict[tuple[str, str], set[str]] = {}
    for index in indexes:
        key = (index["schema"], index["table"])
        index_columns.setdefault(key, set()).update(index["columns"])
    for key, table in merged.items():
        for name in table.primary_key:
            index_columns.setdefault(key, set()).add(name)
        for unique in table.uniques:
            index_columns.setdefault(key, set()).update(unique)

    # Composite keys of VARCHAR(191) overflow InnoDB's 3072-byte limit from
    # four columns on. Size every indexed string column of a table so that all
    # of its key columns together stay within budget.
    for key, table in merged.items():
        key_columns = {c for c in index_columns.get(key, set()) if c in table.columns}
        limit = min(INDEX_COLUMN_LIMIT, max(8, 768 // max(1, len(key_columns))))
        for name in key_columns:
            table.columns[name].key_len = limit

    return {
        "tables": merged,
        "ownership_conflicts": ownership_conflicts,
        "indexes": indexes,
        "index_columns": index_columns,
        "pk_fixes": pk_fixes,
        "row_identity_notes": row_identity_notes,
        "observed_tables": observed_tables,
        "observed_columns": observed_columns,
        "observed_triggers": observed_triggers,
        "doc_columns": doc_columns,
        "triggers": trigger_statements,
        "stats": ddl["stats"],
        "unresolved": [s for s in statements if s["unresolved"]],
    }


SCHEMA_FILES = {
    "game_data": "10-game_data.sql",
    "player_data": "20-player_data.sql",
    "trade_data": "30-trade_data.sql",
    "impart_data": "40-impart_data.sql",
    "message_data": "50-message_data.sql",
    "legacy_activity": "60-legacy-activity.sql",
}

NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")

# MySQL versions of the triggers the application really creates when it starts
# (recorded in ``_build/observed.json``), keyed by trigger name. They are ported
# by hand: ``RAISE(ABORT, msg)`` is ``SIGNAL``, ``a IS b`` between values is
# ``a <=> b``. A trigger the application creates that is not listed here is
# reported as untranslated rather than silently dropped.
MYSQL_TRIGGERS: dict[str, tuple[str, str]] = {
    # SQLite: BEFORE UPDATE OF stone_num ... WHEN NEW.stone_num IS NOT OLD.stone_num
    #         AND NEW.stone_num_exact IS OLD.stone_num_exact -> RAISE(ABORT, ...)
    "impart_crystal_exact_write_guard": (
        "impart_data",
        "CREATE TRIGGER IF NOT EXISTS `impart_crystal_exact_write_guard`\n"
        "BEFORE UPDATE ON `xiuxian_impart` FOR EACH ROW\n"
        "BEGIN\n"
        "  IF NOT (NEW.`stone_num` <=> OLD.`stone_num`)\n"
        "     AND (NEW.`stone_num_exact` <=> OLD.`stone_num_exact`) THEN\n"
        "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'crystal balance write requires exact shadow';\n"
        "  END IF;\n"
        "END",
    ),
}


def emit(result: dict[str, Any]) -> dict[str, Any]:
    tables: dict[tuple[str, str], Table] = result["tables"]
    indexes: list[dict[str, Any]] = result["indexes"]
    index_columns: dict[tuple[str, str], set[str]] = result["index_columns"]

    counts: dict[str, int] = {schema: 0 for schema in SCHEMA_ORDER}
    skipped: list[str] = []
    todo_tables: list[str] = []
    todo_columns: list[tuple[str, str]] = []
    index_notes: list[str] = []
    used_index_names: dict[str, set[str]] = {}
    no_pk: list[str] = []
    duplicate_tables: list[tuple[str, int]] = []

    for schema in SCHEMA_ORDER:
        selected = sorted(
            ((name, table) for (s, name), table in tables.items() if s == schema),
            key=lambda item: item[0],
        )
        lines = [schema_header(schema)]
        for name, table in selected:
            if not NAME_RE.match(name):
                skipped.append(f"{schema}.{name}（表名含非 ASCII 或非法字符）")
                continue
            if not table.columns:
                skipped.append(
                    f"{schema}.{name}（列为运行时配置动态生成，静态无法提取）"
                )
                continue
            if not table.primary_key:
                no_pk.append(f"{schema}.{name}")
            if len(table.definitions) > 1:
                duplicate_tables.append((f"{schema}.{name}", len(table.definitions)))
            if not table.purpose:
                todo_tables.append(f"{schema}.{name}")
            for column in table.columns.values():
                if column.comment_source == "todo":
                    todo_columns.append((f"{schema}.{name}", column.name))
            indexed = index_columns.get((schema, name), set())
            body = render_table(table, indexed, result["doc_columns"].get(name, {}))
            origin = ""
            if table.definitions:
                first = table.definitions[0]
                origin = f"-- 定义: {first['file']}:{first['lineno']}"
            lines.append(f"\n{origin}\n{body}")
            counts[schema] += 1

        body_text = "\n".join(lines) + "\n"
        (OUT / SCHEMA_FILES[schema]).write_text(body_text, encoding="utf-8")

    # --- indexes ---------------------------------------------------------
    index_lines = [
        "-- " + "=" * 74 + "\n",
        "-- 索引：来源为源码中的 CREATE [UNIQUE] INDEX\n",
        "-- " + "=" * 74 + "\n",
        "SET NAMES utf8mb4;\n",
    ]
    grouped: dict[str, list[dict[str, Any]]] = {}
    for index in indexes:
        grouped.setdefault(index["schema"], []).append(index)
    for schema in IMPORT_SCHEMAS:
        entries = grouped.get(schema)
        if not entries:
            continue
        index_lines.append(f"\nUSE {qi(schema)};\n")
        for index in sorted(entries, key=lambda i: (i["table"], i["name"])):
            if not NAME_RE.match(index["table"]):
                skipped.append(f"index {index['name']}（表名非法）")
                continue
            table = tables.get((schema, index["table"]))
            if table is None:
                lowered = index["table"].lower()
                for (candidate_schema, candidate_name), candidate in tables.items():
                    if candidate_schema == schema and candidate_name.lower() == lowered:
                        table = candidate
                        break
            if table is None:
                index_notes.append(
                    f"{schema}.{index['table']}.{index['name']} — 跳过：表未生成"
                )
                continue
            usable = [c for c in index["columns"] if c in table.columns]
            dropped = [c for c in index["columns"] if c not in table.columns]
            if dropped:
                index_notes.append(
                    f"{schema}.{index['table']}.{index['name']} — 跳过表达式列 "
                    f"{dropped}（MySQL 函数索引需改写为 ((expr)) 语法）"
                )
            if not usable:
                continue
            columns = ", ".join(qi(c) for c in usable)
            unique = "UNIQUE " if index["unique"] else ""
            # MySQL has no CREATE INDEX IF NOT EXISTS and requires index names
            # to be unique per schema; derive a deterministic name.
            # Keep the source name: application code refers to it
            # (``CREATE INDEX IF NOT EXISTS <name>``). MySQL requires index
            # names to be unique per schema, so a clash gets the table appended.
            base = index["name"] if NAME_RE.match(index["name"]) else "idx"
            used = used_index_names.setdefault(schema, set())
            index_name = base
            if index_name in used:
                index_name = f"{base}_{index['table']}"[:64]
            if index_name in used:
                index_notes.append(f"{schema}.{index['table']}.{index['name']} 名称重复，已跳过")
                continue
            used.add(index_name)
            index_lines.append(
                f"CREATE {unique}INDEX {qi(index_name)} "
                f"ON {qi(index['table'].lower())} ({columns});"
            )
            index_notes.append(
                f"{schema}.{index['table']}.{index['name']} ← {index['file']}:{index['lineno']}"
            )
    (OUT / "90-indexes.sql").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    # --- triggers --------------------------------------------------------
    trigger_lines = [
        "-- " + "=" * 74 + "\n",
        "-- 触发器：应用启动时实际创建的触发器，已按 MySQL 语法移植；可重复导入\n",
        "-- 源码中出现但启动不创建的触发器仅以 SQLite 原文列在末尾，供参考\n",
        "-- " + "=" * 74 + "\n",
        "SET NAMES utf8mb4;\n",
    ]
    untranslated: list[str] = []
    ported: list[str] = []
    for schema, name, original in result["observed_triggers"]:
        port = MYSQL_TRIGGERS.get(name)
        if port is None:
            untranslated.append(f"{schema}.{name}")
            trigger_lines.append(f"\n-- 未移植（启动时创建）: {schema}.{name}\n-- SQLite 原文: {' '.join(original.split())}\n")
            continue
        target, body = port
        ported.append(f"{target}.{name}")
        trigger_lines.append(
            f"\nUSE `{target}`;\nDELIMITER $$\n{body}$$\nDELIMITER ;\n"
        )
    for statement in result["triggers"]:
        trigger_lines.append(
            f"\n-- 来源: {statement['file']}:{statement['lineno']}\n"
            f"-- SQLite 原文（启动不创建，参考）:\n-- {statement['sql'].strip()}\n"
        )
    (OUT / "95-triggers.sql").write_text("\n".join(trigger_lines) + "\n", encoding="utf-8")
    result["triggers_ported"] = ported
    result["triggers_untranslated"] = untranslated

    # --- verify ----------------------------------------------------------
    verify = [
        "-- 导入后自检：表数量、字段数量、注释缺失\n",
        "SELECT TABLE_SCHEMA AS db, COUNT(*) AS tables_count\n",
        "FROM information_schema.TABLES\n",
        "WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')\n",
        "  AND TABLE_TYPE = 'BASE TABLE'\n",
        "GROUP BY TABLE_SCHEMA ORDER BY TABLE_SCHEMA;\n\n",
        "-- 表注释缺失\n",
        "SELECT TABLE_SCHEMA, TABLE_NAME FROM information_schema.TABLES\n",
        "WHERE TABLE_SCHEMA LIKE '%data%' AND TABLE_COMMENT = '';\n\n",
        "-- 字段注释缺失\n",
        "SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS\n",
        "WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')\n",
        "  AND COLUMN_COMMENT = '';\n\n",
        "-- 无主键表\n",
        "SELECT t.TABLE_SCHEMA, t.TABLE_NAME FROM information_schema.TABLES t\n",
        "LEFT JOIN information_schema.TABLE_CONSTRAINTS c\n",
        "  ON c.TABLE_SCHEMA = t.TABLE_SCHEMA AND c.TABLE_NAME = t.TABLE_NAME\n",
        " AND c.CONSTRAINT_TYPE = 'PRIMARY KEY'\n",
        "WHERE t.TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')\n",
        "  AND t.TABLE_TYPE = 'BASE TABLE' AND c.CONSTRAINT_NAME IS NULL;\n",
    ]
    (OUT / "99-verify.sql").write_text("".join(verify), encoding="utf-8")

    # --- schemas ---------------------------------------------------------
    # Databases only. Accounts and grants are deliberately not created here:
    # built-in weak passwords must never ship with a project.
    schema_sql = [
        "-- " + "=" * 74 + "\n",
        "-- 新建 5 个业务库（旧活动库不创建，只作迁移来源）\n",
        "-- 排序规则用 utf8mb4_bin：操作 ID 等标识按字节精确比较，与 SQLite 的 = 行为一致\n",
        "-- " + "=" * 74 + "\n",
        "SET NAMES utf8mb4;\n\n",
    ]
    for schema in SCHEMA_ORDER:
        name, source, purpose = SCHEMA_TITLE[schema]
        schema_sql.append(f"-- {name}: {purpose}\n--   原 SQLite 文件: {source}\n")
        if schema in IMPORT_SCHEMAS:
            schema_sql.append(
                f"CREATE DATABASE IF NOT EXISTS {qi(name)} "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;\n\n"
            )
        else:
            schema_sql.append("-- 非目标库，不创建。\n\n")
    (OUT / "00-create-schemas.sql").write_text("".join(schema_sql), encoding="utf-8")

    # --- review ----------------------------------------------------------
    total_tables = sum(counts.values())
    total_columns = sum(len(t.columns) for t in tables.values())
    docs_columns = sum(
        1 for t in tables.values() for c in t.columns.values() if c.comment_source == "docs"
    )
    auto_columns = sum(
        1 for t in tables.values() for c in t.columns.values() if c.comment_source == "auto"
    )
    review = [
        "# 生成复核清单\n\n",
        "由 `tools/convert.py` 自动生成，请勿手工编辑。\n\n",
        "## 1. 生成结果\n\n",
        "| schema | 表数 |\n| --- | ---: |\n",
    ]
    for schema in SCHEMA_ORDER:
        review.append(f"| {schema} | {counts[schema]} |\n")
    review.append(
        f"\n- 表总数：**{total_tables}**\n"
        f"- 字段总数：**{total_columns}**\n"
        f"- 注释来自人工文档：**{docs_columns}**\n"
        f"- 注释由规则生成 `[auto]`：**{auto_columns}**\n"
        f"- 注释缺失 `[TODO]`：**{len(todo_columns)}**\n"
        f"- 索引：**{len(indexes)}**\n"
        f"- 触发器：启动时实际创建 **{len(result['triggers_ported']) + len(result['triggers_untranslated'])}** 个，"
        f"已移植 **{len(result['triggers_ported'])}** 个，未移植 **{len(result['triggers_untranslated'])}** 个"
        f"（源码中另有 {len(result['triggers'])} 处 CREATE TRIGGER，启动不创建）\n"
    )

    review.append("\n## 2. 无主键表\n\n")
    if no_pk:
        review.append(
            "MySQL InnoDB 无主键会生成隐藏聚簇索引，且原 `rowid` 语义丢失。"
            "建议补 `id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY`：\n\n"
        )
        for name in no_pk:
            review.append(f"- `{name}`\n")
    else:
        review.append("无。\n")

    review.append("\n### 表归属冲突\n\n")
    conflicts = result.get("ownership_conflicts") or []
    review.extend(f"- {c}\n" for c in conflicts) if conflicts else review.append("无。\n")
    review.append("\n### 主键修正\n\n")
    for note in result["pk_fixes"]:
        review.append(f"- {note}\n")

    review.append("\n### 按启动产物补全（`_build/observed.json`）\n\n")
    review.append(
        "静态提取看不到运行时拼接的 SQL，且把每个表名只归到一个库；"
        "应用启动后实际在各库建出的表，以下为静态结果之外补上的部分：\n\n"
    )
    review.append(f"- 补充的表：**{len(result['observed_tables'])}**\n")
    for name in result["observed_tables"]:
        review.append(f"  - `{name}`\n")
    review.append(f"- 补充的列：**{len(result['observed_columns'])}**\n")
    for name in result["observed_columns"]:
        review.append(f"  - `{name}`\n")

    review.append("\n## 3. 被重复定义的表（已合并）\n\n")
    review.append("同表多处以「后定义优先 + 字段并集」合并。定义次数 ≥2 的清单：\n\n")
    for name, count in sorted(duplicate_tables, key=lambda x: -x[1])[:80]:
        review.append(f"- `{name}` — {count} 处\n")
    if len(duplicate_tables) > 80:
        review.append(f"- …… 其余 {len(duplicate_tables) - 80} 项见 `_build/ddl.json`\n")

    review.append("\n## 4. 表注释缺失 `[TODO]`\n\n")
    if todo_tables:
        for name in todo_tables:
            review.append(f"- `{name}`\n")
    else:
        review.append("无。\n")

    review.append("\n## 5. 未解析的语句（需人工确认）\n\n")
    unresolved = result["unresolved"]
    if unresolved:
        review.append(f"共 {len(unresolved)} 条，多为兼容层动态拼接的 `ALTER TABLE ADD COLUMN`：\n\n")
        for statement in unresolved[:120]:
            review.append(
                f"- `{statement['file']}:{statement['lineno']}` {statement['kind']}\n"
            )
            review.append(f"  ```sql\n  {statement['sql'][:200].replace(chr(10), ' ')}\n  ```\n")
    else:
        review.append("无。\n")

    review.append("\n## 6. 跳过的表\n\n")
    if skipped:
        for name in skipped:
            review.append(f"- `{name}`\n")
    else:
        review.append("无。\n")

    review.append("\n## 7. 索引清单\n\n")
    for note in index_notes:
        review.append(f"- {note}\n")

    (OUT / "review.md").write_text("".join(review), encoding="utf-8")

    return {
        "counts": counts,
        "total_tables": total_tables,
        "total_columns": total_columns,
        "docs_columns": docs_columns,
        "auto_columns": auto_columns,
        "todo_columns": len(todo_columns),
        "no_pk": len(no_pk),
        "indexes": len(indexes),
        "triggers": len(result["triggers"]),
        "triggers_ported": len(result["triggers_ported"]),
        "triggers_untranslated": len(result["triggers_untranslated"]),
        "skipped": len(skipped),
        "unresolved": len(unresolved),
        "duplicates": len(duplicate_tables),
        "observed_tables": len(result["observed_tables"]),
        "observed_columns": len(result["observed_columns"]),
    }


def main() -> int:
    result = build()
    summary = emit(result)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
