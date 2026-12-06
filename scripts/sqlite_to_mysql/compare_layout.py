#!/usr/bin/env python3
"""Does a MySQL instance hold every table, column and index the application builds?

Compares ``_build/observed.json`` (what the application creates when it starts
on SQLite, recorded by ``docs-bk/database-info/mysql-db/tools/observe.py``) with
``information_schema`` of a MySQL server whose schemas were created from the
generated SQL. Names are compared case-insensitively, as SQLite does.

    python scripts/sqlite_to_mysql/compare_layout.py --socket /tmp/xiuxian-mysql80/mysql.sock

Exit status 1 when a table, column or plain index is missing. Expression indexes
are listed on their own: they have no plain MySQL equivalent and are not needed
for correctness.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OBSERVED = ROOT / "docs-bk" / "database-info" / "mysql-db" / "_build" / "observed.json"
SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")
INDEX_COLUMNS = re.compile(r"\(\s*([^)]*)\)")


def is_expression_index(sql: str) -> bool:
    """An index over an expression (``CASE``, ``CAST``, a function call).

    SQLite uses them to speed up ``ORDER BY`` on columns that may hold numbers
    beyond int64. MySQL stores those columns as ``DECIMAL(65,0)``, which orders
    natively, so they are not generated; the plain-column indexes are.
    """
    head = re.split(r"\sWHERE\s", sql, maxsplit=1, flags=re.IGNORECASE)[0]
    return head.count("(") > 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--socket", required=True)
    parser.add_argument("--user", default="root")
    parser.add_argument("--show", type=int, default=40, help="names listed per gap")
    args = parser.parse_args()

    if not OBSERVED.exists():
        print(f"{OBSERVED} not found; run docs-bk/database-info/mysql-db/tools/observe.py first", file=sys.stderr)
        return 2
    observed = json.loads(OBSERVED.read_text(encoding="utf-8"))["schemas"]

    import mysql.connector

    cnx = mysql.connector.connect(user=args.user, unix_socket=args.socket)
    cur = cnx.cursor()
    failed = False
    print(
        f"{'schema':13} {'sqlite':>6} {'missing tables':>15} {'missing columns':>16} "
        f"{'missing indexes':>16} {'expression':>12}"
    )
    for schema in SCHEMAS:
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (schema,))
        tables = {row[0].lower() for row in cur.fetchall()}
        cur.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = %s", (schema,))
        columns: dict[str, set[str]] = {}
        for table, column in cur.fetchall():
            columns.setdefault(table.lower(), set()).add(column.lower())
        cur.execute("SELECT table_name, index_name FROM information_schema.statistics WHERE table_schema = %s", (schema,))
        indexes = {(table.lower(), name.lower()) for table, name in cur.fetchall()}

        missing_tables: list[str] = []
        missing_columns: list[str] = []
        for name, info in observed[schema]["tables"].items():
            if name.lower() not in tables:
                missing_tables.append(name)
                continue
            for column in info["columns"]:
                if column.lower() not in columns.get(name.lower(), set()):
                    missing_columns.append(f"{name}.{column}")
        missing_indexes: list[str] = []
        expression_indexes: list[str] = []
        for item in observed[schema]["indexes"]:
            if (item["table"].lower(), item["name"].lower()) in indexes:
                continue
            (expression_indexes if is_expression_index(item["sql"]) else missing_indexes).append(
                f"{item['table']}.{item['name']}"
            )
        print(
            f"{schema:13} {len(observed[schema]['tables']):6} {len(missing_tables):15} "
            f"{len(missing_columns):16} {len(missing_indexes):16} {len(expression_indexes):12}"
        )
        failed = failed or bool(missing_tables or missing_columns or missing_indexes)
        for label, names in (
            ("tables", missing_tables),
            ("columns", missing_columns),
            ("indexes", missing_indexes),
            ("expression indexes (not generated)", expression_indexes),
        ):
            if names:
                shown = ", ".join(names[: args.show]) + (" ..." if len(names) > args.show else "")
                print(f"  {label}: {shown}")
    cnx.close()
    print("RESULT:", "gaps found" if failed else "complete")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
