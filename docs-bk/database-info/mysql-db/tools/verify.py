"""S5: Parse every generated ``.sql`` with sqlglot in MySQL dialect.

The goal is to catch syntax errors before anyone points ``mysql`` at these
files. Statements sqlglot cannot represent (``CREATE DATABASE`` options,
``GRANT``, ``SET``) are listed separately and are not treated as failures.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import sqlglot
from sqlglot.errors import ParseError

BASE = Path(__file__).resolve().parents[1]

SQL_FILES = [
    "00-create-schemas.sql",
    "10-game_data.sql",
    "20-player_data.sql",
    "30-trade_data.sql",
    "40-impart_data.sql",
    "50-message_data.sql",
    "60-optional-activity_data.sql",
    "65-optional-guishi_trade_data.sql",
    "90-indexes.sql",
    "99-verify.sql",
]

# sqlglot is a query-oriented parser; these statements are valid MySQL but not
# part of its grammar surface.
SKIP_PREFIXES = (
    "SET ",
    "USE ",
    "GRANT ",
    "FLUSH ",
    "CREATE USER",
    "CREATE DATABASE",
    "SELECT ",  # 99-verify.sql checks information_schema, already valid SQL
)


def split_statements(text: str) -> list[str]:
    """Split on ``;`` outside quotes and comments."""
    statements: list[str] = []
    current: list[str] = []
    index = 0
    quote: str | None = None
    length = len(text)
    while index < length:
        char = text[index]
        if quote:
            current.append(char)
            if char == quote:
                if index + 1 < length and text[index + 1] == quote:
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
        if char == "-" and text[index : index + 2] == "--":
            newline = text.find("\n", index)
            if newline < 0:
                break
            index = newline + 1
            continue
        if char == ";":
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
            index += 1
            continue
        current.append(char)
        index += 1
    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def main() -> int:
    report: dict[str, object] = {}
    failures = 0
    checked = 0
    skipped = 0

    for filename in SQL_FILES:
        path = BASE / filename
        if not path.exists():
            report[filename] = {"error": "missing"}
            failures += 1
            continue

        text = path.read_text(encoding="utf-8")
        errors: list[str] = []
        file_checked = 0
        file_skipped = 0
        for statement in split_statements(text):
            upper = statement.lstrip().upper()
            if any(upper.startswith(prefix) for prefix in SKIP_PREFIXES):
                file_skipped += 1
                continue
            try:
                sqlglot.parse_one(statement, dialect="mysql")
                file_checked += 1
            except ParseError as exc:
                errors.append(f"{exc}\n--- statement ---\n{statement[:400]}")
        checked += file_checked
        skipped += file_skipped
        if errors:
            failures += len(errors)
        report[filename] = {
            "checked": file_checked,
            "skipped": file_skipped,
            "errors": len(errors),
            "samples": errors[:3],
        }

    report["summary"] = {
        "checked_statements": checked,
        "skipped_statements": skipped,
        "parse_errors": failures,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
