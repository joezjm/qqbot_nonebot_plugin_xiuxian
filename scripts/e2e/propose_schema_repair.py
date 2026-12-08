#!/usr/bin/env python3
"""Turn refused runtime ``ALTER TABLE ... ADD COLUMN`` errors into repair statements.

On MySQL a unit of work refuses to change the schema and names the statement it
refused::

    column player_data.statistics.渡劫次数 does not exist; ...:
        ALTER TABLE player_data.`statistics` ADD COLUMN `渡劫次数` INTEGER

The schema is owned by the migration step, so every such refusal is a column
the generated DDL never saw (the source builds these names at run time).
This script reads the latest end-to-end report, extracts the refused
statements and writes idempotent guarded repairs:

    .venv/bin/python scripts/e2e/propose_schema_repair.py            # print the proposals
    .venv/bin/python scripts/e2e/propose_schema_repair.py --collect FILE   # write them to FILE

Nothing here touches the database: the output is reviewed by hand, moved into
``91-core-runtime.sql`` and applied by ``install_macos.sh update``.

Only ``ADD COLUMN`` is handled; the statement text is taken verbatim from the
refusal, so no type is guessed here.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPORT_ROOT = REPO / "doc" / "e2e-reports"
PATTERN = re.compile(
    r"column (?P<col_schema>\w+)\.(?P<col_table>[^\s.]+)\.(?P<col_column>[^\s]+) does not exist;[^\n]*?:\s*"
    r"ALTER TABLE (?:`?(?P<schema>\w+)`?\.)?`(?P<table>\w+)` "
    r"ADD COLUMN `(?P<column>[^`]+)` (?P<definition>[^\n\\]+)"
)


def repairs_from(report_dir: Path) -> dict[tuple[str, str, str], str]:
    """(schema, table, column) -> definition, from every report in the directory tree."""
    found: dict[tuple[str, str, str], str] = {}
    for path in report_dir.rglob("report.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        texts: list[str] = []

        def walk(node) -> None:
            if isinstance(node, dict):
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
            elif isinstance(node, str):
                texts.append(node)

        walk(data)
        for text in texts:
            for match in PATTERN.finditer(text):
                schema = match.group("schema") or match.group("col_schema")
                table, column, definition = match.group("table"), match.group("column"), match.group("definition")

                found.setdefault((schema, table, column), definition.strip())
    return found


def guard(schema: str, table: str, column: str, definition: str) -> str:
    not_null = "NOT NULL" in definition.upper()
    # A NOT NULL column needs a default or existing rows cannot be filled.
    default = "" if not ("DEFAULT" in definition.upper() or not not_null) else " DEFAULT 0"
    return f"""USE `{schema}`;
SET @ddl = IF(
  (SELECT COUNT(*) FROM information_schema.columns
    WHERE table_schema = DATABASE() AND table_name = '{table}' AND column_name = '{column}') = 0,
  'ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}{default}', 'DO 0');
PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="run the repairs on the local MySQL")
    parser.add_argument("--mysql-socket", default="/tmp/mysql.sock")
    parser.add_argument("--mysql-user", default="root")
    parser.add_argument("--collect", metavar="FILE", help="append the generated SQL to this file")
    args = parser.parse_args()

    found = repairs_from(REPORT_ROOT)
    if not found:
        print("no refused ADD COLUMN statements found in the reports")
        return 0
    sql = "".join(guard(*key, definition) for key, definition in sorted(found.items()))
    for (schema, table, column), definition in sorted(found.items()):
        print(f"-- {schema}.{table}.{column}: {definition}", file=sys.stderr)
    if args.collect:
        Path(args.collect).write_text(sql, encoding="utf-8")
    # End-to-end tests never alter database tables. Repairs are proposals only:
    # they go into docs-bk/database-info/mysql-db/91-core-runtime.sql and are applied
    # by `install_macos.sh update`, like every other schema change.
    if args.apply:
        print("refused: end-to-end tests do not alter tables; hand the SQL to 91-core-runtime.sql "
              "and run `install_macos.sh update`", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
