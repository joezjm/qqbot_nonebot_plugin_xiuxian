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
    "activity_data",
    "guishi_trade_data",
]

SCHEMA_TITLE = {
    "game_data": ("game_data", "xiuxian.db", "主游戏库：玩家主表、宗门、背包、副本、战斗、经济、活动回执"),
    "player_data": ("player_data", "player.db", "玩家个人数据：伙伴、命途、统计宽表、天赋、附灵"),
    "trade_data": ("trade_data", "trade.db", "交易：挂单、成交、拍卖、平台回执"),
    "impart_data": ("impart_data", "xiuxian_impart.db", "传承/虚神界：传承任务、属性继承"),
    "message_data": ("message_data", "message.db", "消息归档：群消息落库与检索"),
    "activity_data": ("activity_data", "activity.db（运行时 ATTACH）", "可选库：活动 BOSS 伤害/里程碑/状态"),
    "guishi_trade_data": ("guishi_trade_data", "guishi_trade.db（运行时 ATTACH）", "可选库：鬼市交易"),
}

PREFIX_TO_SCHEMA = {
    "player_data": "player_data",
    "game_data": "game_data",
    "trade_data": "trade_data",
    "impart_data": "impart_data",
    "message_data": "message_data",
    "activity": "activity_data",
    "guishi_trade": "guishi_trade_data",
    "legacy_trade": "trade_data",
}

ALLOW_KEY_TO_SCHEMA = {
    "player_database": "player_data",
    "trade_database": "trade_data",
    "impart_database": "impart_data",
    "message_database": "message_data",
}

INT_TYPES = {"INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT", "MEDIUMINT"}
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

JSON_HINTS = ("payload", "result", "json", "items", "snapshot", "state", "metadata", "config")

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
        if upper.startswith("UNIQUE"):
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
        if upper.startswith("CHECK"):
            inside = re.search(r"\((.*)\)", item, re.DOTALL)
            if inside:
                table.checks.append("(" + inside.group(1).strip() + ")")
            continue
        if upper.startswith("FOREIGN KEY") or upper.startswith("CONSTRAINT"):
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
    if not any(type_sql.upper().startswith(t) for t in TEXT_TYPES):
        return False
    lowered = name.lower()
    return any(hint in lowered for hint in JSON_HINTS)


def is_overflow_column(name: str) -> bool:
    lowered = name.lower()
    return any(hint in lowered for hint in OVERFLOW_HINTS)


def mysql_type(column: Column, indexed: bool) -> str:
    declared = column.type_sql.strip()
    upper = declared.upper()

    base = upper.split("(")[0].strip()

    if base in INT_TYPES:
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
        if column.default and "CURRENT_TIMESTAMP" in column.default.upper():
            # TEXT cannot carry CURRENT_TIMESTAMP in MySQL; the source intent
            # is clearly a timestamp column.
            return "DATETIME(6)"
        if column.primary_key or indexed:
            return f"VARCHAR({INDEX_COLUMN_LIMIT})"
        if is_json_column(column.name, declared):
            return "JSON"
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
    if mysql_type_sql == "JSON":
        # MySQL forbids defaults on JSON before 8.0.13; keep the expression form.
        return value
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


def render_table(table: Table, indexed_columns: set[str], doc_columns: dict[str, str]) -> str:
    lines: list[str] = []
    comment_notes: list[str] = []

    for column in table.columns.values():
        declared = column.type_sql.upper()
        type_sql = mysql_type(column, column.name in indexed_columns)
        if column.primary_key:
            column.not_null = True
        if column.name in table.primary_key:
            column.not_null = True

        pieces = [qi(column.name), type_sql]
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
        if column.check and not column.primary_key:
            check_sql = column.check.replace("||", "CONCAT")
            if "||" in column.check:
                comment_notes.append(
                    f"列 `{column.name}` 的 CHECK 含 `||`，已改为 CONCAT，需复核：{column.check}"
                )
            pieces.append("CHECK " + check_sql)

        pieces.append("COMMENT '" + sql_comment(column_comment(column)) + "'")
        lines.append("  " + " ".join(pieces))

        if declared != type_sql and declared not in {"", type_sql}:
            if type_sql.startswith("VARCHAR") and declared.startswith("TEXT"):
                comment_notes.append(
                    f"列 `{column.name}` 由 TEXT 收窄为 {type_sql}（参与索引）"
                )

    if table.primary_key:
        lines.append(
            "  PRIMARY KEY (" + ", ".join(qi(c) for c in table.primary_key) + ")"
        )
    for unique in table.uniques:
        lines.append(
            "  UNIQUE KEY " + qi("uk_" + "_".join(unique)[:60]) + " ("
            + ", ".join(qi(c) for c in unique) + ")"
        )
    for check in table.checks:
        rendered = check
        if "||" in rendered:
            rendered = rendered.replace("||", "CONCAT")
            comment_notes.append(f"表级 CHECK 含 `||`，已改为 CONCAT，需复核：{check}")
        lines.append("  CHECK " + rendered)

    purpose = table.purpose or f"[TODO] {table.name} 用途待补充"
    prefix_comment = ""
    if not table.purpose:
        prefix_comment = "[auto] "
    body = ",\n".join(lines)
    ddl = (
        f"DROP TABLE IF EXISTS {qi(table.name)};\n"
        f"CREATE TABLE {qi(table.name)} (\n{body}\n) "
        f"ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci "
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
        "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n"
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
    # A table belongs to the schema of the *earliest* migration that creates
    # it. Later migrations may run against another database's version list
    # (arena.001 in game_db, arena.006 in player_db) but they extend the same
    # physical table, so the first owner wins.
    owner: dict[str, str] = dict(explicit)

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
        if table.name in owner:
            table.schema = owner[table.name]
        else:
            table.schema = resolve_schema(table, version, allow, excluded)
            owner[table.name] = table.schema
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
        elif bare in explicit:
            schema = explicit[bare]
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
        elif len(set(candidates)) == 1:
            index["schema"] = candidates[0]
        else:
            version = version_of(statement["scope"], migrations)
            index["schema"] = resolve_schema(Table(name=index["table"]), version, allow, excluded)
        indexes.append(index)

    index_columns: dict[tuple[str, str], set[str]] = {}
    for index in indexes:
        key = (index["schema"], index["table"])
        index_columns.setdefault(key, set()).update(index["columns"])
    for key, table in merged.items():
        for name in table.primary_key:
            index_columns.setdefault(key, set()).add(name)
        for unique in table.uniques:
            index_columns.setdefault(key, set()).update(unique)

    return {
        "tables": merged,
        "indexes": indexes,
        "index_columns": index_columns,
        "pk_fixes": pk_fixes,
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
    "activity_data": "60-optional-activity_data.sql",
    "guishi_trade_data": "65-optional-guishi_trade_data.sql",
}

NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def emit(result: dict[str, Any]) -> dict[str, Any]:
    tables: dict[tuple[str, str], Table] = result["tables"]
    indexes: list[dict[str, Any]] = result["indexes"]
    index_columns: dict[tuple[str, str], set[str]] = result["index_columns"]

    counts: dict[str, int] = {schema: 0 for schema in SCHEMA_ORDER}
    skipped: list[str] = []
    todo_tables: list[str] = []
    todo_columns: list[tuple[str, str]] = []
    index_notes: list[str] = []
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
    for schema in SCHEMA_ORDER:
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
            index_lines.append(
                f"CREATE {unique}INDEX IF NOT EXISTS {qi(index['name'])} "
                f"ON {qi(index['table'])} ({columns});"
            )
            index_notes.append(
                f"{schema}.{index['table']}.{index['name']} ← {index['file']}:{index['lineno']}"
            )
    (OUT / "90-indexes.sql").write_text("\n".join(index_lines) + "\n", encoding="utf-8")

    # --- triggers --------------------------------------------------------
    trigger_lines = [
        "-- " + "=" * 74 + "\n",
        "-- 触发器：SQLite 原文，需按 MySQL 语法逐条人工改写后启用\n",
        "-- 原先依赖 rowid / RAISE(IGNORE) 的逻辑在 MySQL 下需重新设计\n",
        "-- " + "=" * 74 + "\n",
        "SET NAMES utf8mb4;\n",
    ]
    for statement in result["triggers"]:
        trigger_lines.append(
            f"\n-- 来源: {statement['file']}:{statement['lineno']}\n"
            f"-- SQLite 原文:\n-- {statement['sql'].strip()}\n"
        )
    (OUT / "95-triggers.sql").write_text("\n".join(trigger_lines) + "\n", encoding="utf-8")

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
    schema_sql = [
        "-- " + "=" * 74 + "\n",
        "-- 新建 5 个主库与 2 个可选库，以及三个账号（按需改密码）\n",
        "-- " + "=" * 74 + "\n",
        "SET NAMES utf8mb4;\n\n",
    ]
    for schema in SCHEMA_ORDER:
        name, source, purpose = SCHEMA_TITLE[schema]
        optional = "（可选库，使用前请确认部署配置）" if schema.startswith(("activity", "guishi")) else ""
        schema_sql.append(
            f"-- {name}: {purpose}{optional}\n"
            f"--   原 SQLite 文件: {source}\n"
            f"CREATE DATABASE IF NOT EXISTS {qi(name)} "
            "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\n\n"
        )
    schema_sql.append(
        "-- 账号：运行时读写 / 只读 / 迁移\n"
        "-- 生产环境请替换密码并限制来源主机\n"
        "CREATE USER IF NOT EXISTS 'xiuxian_rw'@'%' IDENTIFIED BY 'change-me-rw';\n"
        "CREATE USER IF NOT EXISTS 'xiuxian_ro'@'%' IDENTIFIED BY 'change-me-ro';\n"
        "CREATE USER IF NOT EXISTS 'xiuxian_migrate'@'%' IDENTIFIED BY 'change-me-migrate';\n\n"
    )
    main_schemas = "('game_data','player_data','trade_data','impart_data','message_data')"
    for grant, user in (
        ("SELECT, INSERT, UPDATE, DELETE", "xiuxian_rw"),
        ("SELECT", "xiuxian_ro"),
        ("ALL PRIVILEGES", "xiuxian_migrate"),
    ):
        for schema in SCHEMA_ORDER:
            schema_sql.append(
                f"GRANT {grant} ON {qi(schema)}.* TO '{user}'@'%';\n"
            )
        schema_sql.append("\n")
    schema_sql.append("FLUSH PRIVILEGES;\n")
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
        f"- 触发器（需手工改写）：**{len(result['triggers'])}**\n"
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

    review.append("\n### 主键修正\n\n")
    for note in result["pk_fixes"]:
        review.append(f"- {note}\n")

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
        "skipped": len(skipped),
        "unresolved": len(unresolved),
        "duplicates": len(duplicate_tables),
    }


def main() -> int:
    result = build()
    summary = emit(result)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
