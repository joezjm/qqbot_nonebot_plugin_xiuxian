#!/usr/bin/env python3
"""Read-only preflight for an offline COPY of the five SQLite databases.

This does not load data or certify a cutover. It checks that the generated
MySQL tables can receive the source rows without obvious loss (missing
columns, NULL in a required column, overlong text, out-of-range integers,
invalid dates). It deliberately prints counts and schema names only, never
values, credentials, player IDs or message bodies.

Only an isolated, *offline* copy is accepted: pass --snapshot-dir with the five
SQLite files and --i-confirm-isolated-copy. Source and MySQL are read-only.
The command refuses the project's data directory, symlinks and uncheckpointed
SQLite WAL/journal files. It never creates tables or inserts rows.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "xiuxian.db": "game_data",
    "player.db": "player_data",
    "trade.db": "trade_data",
    "xiuxian_impart.db": "impart_data",
    "message.db": "message_data",
}
_INTEGER = re.compile(r"^[+-]?[0-9]+$")
_INTEGER_TYPES = {"tinyint", "smallint", "mediumint", "int", "integer", "bigint"}
_LIMITS = {"tinyint": 8, "smallint": 16, "mediumint": 24, "int": 32, "integer": 32, "bigint": 64}
_TEXT_TYPES = {"char", "varchar", "tinytext", "text", "mediumtext", "longtext", "enum", "set"}


def isolated_snapshot(path: Path) -> tuple[Path, list[str]]:
    """Return safe directory and structural problems, without touching any DB."""
    issues: list[str] = []
    if path.is_symlink() or not path.is_dir():
        return path, ["snapshot directory is not an existing, non-symlink directory"]
    path = path.resolve()
    data = (ROOT / "data").resolve()
    if path == data or data in path.parents or path == ROOT or ROOT in path.parents:
        issues.append("source is inside the project: supply an isolated offline copy")
    for name in FILES:
        item = path / name
        if item.is_symlink() or not item.is_file():
            issues.append(f"{name}: missing or symlink")
        for suffix in ("-wal", "-journal", "-shm"):
            if (path / (name + suffix)).exists():
                issues.append(f"{name}: uncheckpointed SQLite sidecar {suffix}")
    return path, issues


def sqlite_source(path: Path) -> sqlite3.Connection:
    # immutable=1 avoids creating *any* SQLite sidecar, even a read-only SHM;
    # isolated_snapshot already ruled out WAL/journal files that immutable skips.
    uri = "file:" + quote(str(path)) + "?mode=ro&immutable=1"
    connection = sqlite3.connect(uri, uri=True)
    connection.execute("PRAGMA query_only=ON")
    return connection


def column_problem(value, meta: tuple) -> str | None:
    """First definite load blocker; never stringify BLOBs or return a value."""
    sql_type, nullable, max_chars, precision, scale = meta
    sql_type = sql_type.lower()
    if value is None:
        return "null_required" if nullable == "NO" else None
    if isinstance(value, (bytes, memoryview)):
        if sql_type in {"binary", "varbinary", "tinyblob", "blob", "mediumblob", "longblob"}:
            return None
        try:
            value = bytes(value).decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return "binary_in_nonbinary_column"
    if sql_type in _TEXT_TYPES:
        if isinstance(value, str) and max_chars is not None and len(value) > max_chars:
            return "text_too_long"
        return None
    if sql_type in _INTEGER_TYPES or sql_type == "decimal":
        raw = str(value).strip()
        if sql_type == "decimal" and (scale or 0) > 0:
            try:
                number = Decimal(raw)
                if not number.is_finite():
                    return "nonfinite_decimal"
                if abs(number.as_tuple().exponent) > scale or len(number.as_tuple().digits) > precision:
                    return "decimal_precision"
            except InvalidOperation:
                return "invalid_decimal"
            return None
        if not _INTEGER.fullmatch(raw):
            return "not_exact_integer"
        number = int(raw)
        if sql_type in _INTEGER_TYPES:
            bits = _LIMITS[sql_type]
            if number < -(1 << (bits - 1)) or number >= (1 << (bits - 1)):
                return "integer_out_of_range"
        elif precision is not None and len(str(abs(number))) > precision:
            return "decimal_precision"
        return None
    if sql_type in {"float", "double"}:
        try:
            if not math.isfinite(float(value)):
                return "nonfinite_float"
        except (ValueError, TypeError, OverflowError):
            return "invalid_float"
    if sql_type in {"date", "datetime", "timestamp"}:
        raw = str(value).strip()
        try:
            parsed = datetime.fromisoformat(raw)
            if (parsed.tzinfo is not None or parsed.year < 1000 or
                    (sql_type == "date" and len(raw) != 10)):
                return "date_requires_explicit_conversion"
        except (ValueError, TypeError):
            return "invalid_date"
    return None


def preflight(source: Path, connection) -> dict:
    """Scan all five source files, streaming rows; target is information_schema."""
    cur = connection.cursor()
    catalog: dict[str, dict[str, dict[str, tuple]]] = {}
    required: dict[str, dict[str, set[str]]] = {}
    for schema in FILES.values():
        cur.execute(
            "SELECT table_name,column_name,data_type,is_nullable,character_maximum_length,"
            "numeric_precision,numeric_scale,column_default,extra FROM information_schema.columns "
            "WHERE table_schema=%s", (schema,),
        )
        tables: dict[str, dict[str, tuple]] = {}
        required_columns: dict[str, set[str]] = {}
        for table, column, dtype, nullable, length, precision, scale, default, extra in cur.fetchall():
            key = table.casefold()
            tables.setdefault(key, {})[column.casefold()] = (
                dtype, nullable, length, precision, scale,
            )
            if nullable == "NO" and default is None and not any(
                marker in (extra or "").lower() for marker in ("auto_increment", "generated")
            ):
                required_columns.setdefault(key, set()).add(column.casefold())
        catalog[schema] = tables
        required[schema] = required_columns
    report: dict[str, dict] = {}
    for filename, schema in FILES.items():
        sqlite = sqlite_source(source / filename)
        try:
            errors = sqlite.execute("PRAGMA quick_check").fetchone()
            if errors is None or errors[0] != "ok":
                raise ValueError(f"{filename}: SQLite quick_check failed")
            items = sqlite.execute(
                "SELECT name,sql FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            tables_report: dict[str, dict] = {}
            for name, definition in items:
                problems: Counter = Counter()
                destination = catalog[schema].get(name.casefold())
                quoted = '"' + name.replace('"', '""') + '"'
                if destination is None:
                    count = sqlite.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0]
                    tables_report[name] = {"rows": count, "blockers": {"table_missing": 1}}
                    continue
                columns = [column for column in sqlite.execute(f"PRAGMA table_xinfo({quoted})")
                           if column[6] == 0]
                names = [column[1] for column in columns]
                known = [(i, destination.get(column.casefold())) for i, column in enumerate(names)]
                for _, meta in known:
                    if meta is None:
                        problems["column_missing"] += 1
                # SQLite's implicit rowid is not part of SELECT *; it must be
                # explicitly preserved during the eventual load for rowid-based
                # queries, especially for TEXT/compound primary keys.
                has_rowid = not re.search(r"\bWITHOUT\s+ROWID\b", definition or "", re.I)
                pk_alias = any(col[5] == 1 and col[2].strip().upper() == "INTEGER"
                               and sum(c[5] > 0 for c in columns) == 1 for col in columns)
                if has_rowid and not pk_alias and "rowid" not in destination:
                    problems["implicit_rowid_missing"] += 1
                projection = ",".join('"' + field.replace('"', '""') + '"' for field in names)
                if not projection:
                    problems["no_source_columns"] += 1
                    tables_report[name] = {"rows": 0, "blockers": dict(problems)}
                    continue
                cursor = sqlite.execute(f"SELECT {projection} FROM {quoted}")
                count = 0
                for row in cursor:
                    count += 1
                    for index, meta in known:
                        if meta is not None:
                            issue = column_problem(row[index], meta)
                            if issue:
                                # Bucket by reason AND schema column, never
                                # disclose the affected row or value.
                                problems[f"{names[index]}.{issue}"] += 1
                if count:
                    source_names = {column.casefold() for column in names}
                    for column in required[schema].get(name.casefold(), set()) - source_names:
                        problems[f"{column}.destination_requires_value"] += 1
                if count or problems:
                    tables_report[name] = {"rows": count, "blockers": dict(problems)}
            report[schema] = tables_report
        finally:
            sqlite.close()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--snapshot-dir", type=Path, required=True)
    parser.add_argument("--socket", required=True)
    parser.add_argument("--user", default=os.environ.get("XIUXIAN_MYSQL_USER", "root"))
    parser.add_argument("--i-confirm-isolated-copy", action="store_true")
    args = parser.parse_args()
    if not args.i_confirm_isolated_copy:
        parser.error("pass --i-confirm-isolated-copy only for an offline copy; source and MySQL are read-only")
    source, issues = isolated_snapshot(args.snapshot_dir)
    if issues:
        print(json.dumps({"preflight": "blocked", "issues": issues}, ensure_ascii=False))
        return 2
    try:
        import mysql.connector

        connection = mysql.connector.connect(
            unix_socket=args.socket, user=args.user,
            password=os.environ.get("XIUXIAN_MYSQL_PASSWORD", ""), autocommit=False,
        )
        try:
            connection.start_transaction(readonly=True)
            report = preflight(source, connection)
        finally:
            connection.rollback()
            connection.close()
    except (sqlite3.Error, ValueError) as exc:
        print(json.dumps({"preflight": "blocked", "error": str(exc).split(":", 1)[0]}, ensure_ascii=False))
        return 2
    except mysql.connector.Error as exc:
        print(json.dumps({"preflight": "blocked", "mysql_errno": exc.errno}, ensure_ascii=False))
        return 2
    blockers = sum(sum(count for count in table["blockers"].values())
                   for schema in report.values() for table in schema.values())
    rows = sum(table["rows"] for schema in report.values() for table in schema.values())
    print(json.dumps({"preflight": "blocked" if blockers else "passed",
                      "tables_with_rows_or_blockers": report, "scanned_rows": rows,
                      "blockers": blockers, "data_migrated": False}, ensure_ascii=False, indent=2))
    return 1 if blockers else 0


if __name__ == "__main__":
    sys.exit(main())
