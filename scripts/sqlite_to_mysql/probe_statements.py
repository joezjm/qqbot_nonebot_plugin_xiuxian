#!/usr/bin/env python3
"""How much of the application's SQL does MySQL accept?

Reads every SQL string the application passes to ``execute`` / ``executemany`` /
``query_one`` / ``query_all`` as a literal, runs it through the same rewrite the
MySQL unit of work applies, and has a throwaway MySQL server *prepare* it (parse
and resolve names, never execute) against the schemas created from the generated
DDL. A statement is accepted when any of the five schemas prepares it, because
the call site does not say which database file it addresses.

    python scripts/sqlite_to_mysql/probe_statements.py \
        --socket /tmp/xiuxian-mysql80/mysql.sock --out /tmp/probe.md

Only syntax and name resolution are proven; the meaning of a statement is the
business flow tests' job (``tests/test_mysql_business_flow.py``).
"""

from __future__ import annotations

import argparse
import ast
import collections
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")
ALIASES = {"guishi_trade": "trade_data", "auction_trade": "trade_data", "guishi_player": "player_data", "activity": "game_data"}
CALLS = {"execute", "executemany", "query_one", "query_all"}
SKIP_HEADS = ("PRAGMA", "ATTACH", "DETACH", "BEGIN", "COMMIT", "END", "ROLLBACK", "SAVEPOINT", "RELEASE")

# Why a statement was refused, by what the SQL contains.
HINTS = [
    ("json_*", re.compile(r"\bjson_(?:extract|each|tree|type|valid|array|object|group_array|set|insert|remove)\b", re.I)),
    ("rowid", re.compile(r"\b(?:rowid|oid|_rowid_)\b", re.I)),
    ("strftime/date", re.compile(r"\b(?:strftime|date|time|datetime|julianday|unixepoch)\s*\(", re.I)),
    ("group_concat", re.compile(r"\bgroup_concat\s*\(", re.I)),
    ("glob", re.compile(r"\bGLOB\b", re.I)),
    ("last_insert_rowid/changes", re.compile(r"\b(?:last_insert_rowid|changes|total_changes|random|randomblob|printf|hex)\s*\(", re.I)),
    ("INSERT OR / ON CONFLICT", re.compile(r"\b(?:INSERT\s+OR|ON\s+CONFLICT|REPLACE\s+INTO)\b", re.I)),
    ("max/min(a,b)", re.compile(r"\b(?:max|min)\s*\([^()]*,", re.I)),
    ("instr/substr/trim/ifnull", re.compile(r"\b(?:instr|substr|ifnull|nullif|iif|coalesce)\s*\(", re.I)),
    ("LIMIT a,b / OFFSET", re.compile(r"\bLIMIT\s+\S+\s*,", re.I)),
    ("indexed by / not indexed", re.compile(r"\b(?:INDEXED\s+BY|NOT\s+INDEXED)\b", re.I)),
    ("RETURNING", re.compile(r"\bRETURNING\b", re.I)),
    ("WITH RECURSIVE", re.compile(r"\bWITH\s+RECURSIVE\b", re.I)),
]


def collect(package: Path) -> tuple[list[tuple[str, int, str]], int]:
    """``(file, line, sql)`` for literal statements, and the number of dynamic ones."""
    found: list[tuple[str, int, str]] = []
    dynamic = 0
    for path in sorted(package.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in CALLS):
                continue
            if not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                found.append((str(path.relative_to(ROOT)), node.lineno, first.value))
            elif isinstance(first, (ast.JoinedStr, ast.BinOp, ast.Name, ast.Call, ast.Attribute, ast.Subscript)):
                dynamic += 1
    return found, dynamic


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--socket", required=True)
    parser.add_argument("--user", default="root")
    parser.add_argument("--out", default="")
    parser.add_argument("--samples", type=int, default=3, help="statements shown per failure group")
    args = parser.parse_args()

    import mysql.connector

    from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_compat as compat
    from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_rewrite
    from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import UnsupportedSql
    from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import bind_named_params, install_functions
    from nonebot_plugin_xiuxian_2.infrastructure.database.dialect import sql_segments

    statements, dynamic = collect(ROOT / "nonebot_plugin_xiuxian_2")
    cnx = mysql.connector.connect(user=args.user, unix_socket=args.socket, sql_mode=mysql_rewrite.SESSION_SQL_MODE)
    cur = cnx.cursor()
    for schema in SCHEMAS:
        install_functions(cnx, schema)

    unique: dict[str, list[tuple[str, int]]] = collections.OrderedDict()
    for file, line, sql in statements:
        unique.setdefault(sql, []).append((file, line))

    skipped = 0
    accepted = 0
    refused: dict[tuple[str, str], list[tuple[str, str]]] = collections.defaultdict(list)
    missing_tables: dict[str, list[str]] = collections.defaultdict(list)
    missing_columns: dict[str, list[str]] = collections.defaultdict(list)

    for number, (sql, sites) in enumerate(unique.items(), 1):
        if number % 200 == 0:
            print(f"  {number}/{len(unique)} accepted={accepted} refused={sum(len(i) for i in refused.values())}", flush=True)
        head = sql.lstrip().upper()
        if (
            not head
            or head.startswith(SKIP_HEADS)
            or compat.is_ddl(sql)
            or compat.create_table(sql)
            or compat.create_index(sql)
            or compat.alter_add(sql)
            or re.fullmatch(r"\s*SELECT\s+changes\(\)(?:\s+AS\s+[A-Za-z_]\w*)?\s*;?\s*", sql, re.I)
        ):
            skipped += 1
            continue
        where = f"{sites[0][0]}:{sites[0][1]}" + (f" (+{len(sites) - 1})" if len(sites) > 1 else "")
        results = []
        for schema in SCHEMAS:
            text = sql
            try:
                if compat.sqlite_master_target(text):
                    text = compat.rewrite_sqlite_master(text, schema, lambda alias: ALIASES.get(alias, alias))
                text, _ = mysql_rewrite.rewrite(text)
            except UnsupportedSql as exc:
                results = [("rewrite", f"unsupported: {exc}")]
                break
            for alias, target in ALIASES.items():
                text = re.sub(rf"(?<![\w`]){alias}\.", f"`{target}`.", text)
            names = {
                name for code, part in sql_segments(text) if code
                for name in re.findall(r"(?<![:\w]):([A-Za-z_]\w*)\b", part)
            }
            if names:
                text, _ = bind_named_params(text, dict.fromkeys(names))
            text = text.replace("%%", "%").replace("%s", "?")
            try:
                cur.execute(f"USE `{schema}`")
                cur.execute("PREPARE probe FROM %s", (text,))
                cur.execute("DEALLOCATE PREPARE probe")
                results = None
                break
            except mysql.connector.Error as exc:
                results.append((str(getattr(exc, "errno", "?")), str(getattr(exc, "msg", exc))))
        if results is None:
            accepted += 1
            continue
        # prefer a real error over "table or schema is not there"
        real = [r for r in results if r[0] not in {"1146", "1049"}]
        code, message = (real or results)[0]
        label = next((name for name, pattern in HINTS if pattern.search(sql)), "other")
        refused[(code, label)].append((where, f"{message[:110]} || {' '.join(sql.split())[:150]}"))
        missing = re.search(r"Table '([^']+)' doesn't exist", message)
        if missing:
            missing_tables[missing.group(1)].append(where)
        unknown = re.search(r"Unknown column '([^']+)' in", message)
        if unknown:
            table = re.search(r"\b(?:UPDATE|FROM|INTO|JOIN)\s+([\w.\"`]+)", sql, re.I)
            key = f"{(table.group(1) if table else '?').replace(chr(34), '').replace(chr(96), '')}.{unknown.group(1)}"
            missing_columns[key].append(where)

    total = len(unique)
    tried = total - skipped
    failed = sum(len(items) for items in refused.values())
    lines = [
        "# MySQL statement probe",
        "",
        f"- literal statements: {len(statements)} call sites, {total} distinct; dynamic (built at run time): {dynamic} call sites",
        f"- not probed (DDL, PRAGMA, ATTACH, transaction control — handled by the compatibility layer): {skipped}",
        f"- prepared by MySQL: {accepted} of {tried}",
        f"- refused: {failed}",
        "",
        "| error | contains | statements |",
        "|---|---|---|",
    ]
    for (code, label), items in sorted(refused.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"| {code} | {label} | {len(items)} |")
    lines.append("")
    lines.append(f"## Objects the statements use but the generated DDL does not create")
    lines.append("")
    lines.append(f"Tables ({len(missing_tables)}):")
    for name, sites in sorted(missing_tables.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- `{name}` — {len(sites)} statements, e.g. `{sites[0]}`")
    lines.append("")
    lines.append(f"Columns ({len(missing_columns)}):")
    for name, sites in sorted(missing_columns.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"- `{name}` — {len(sites)} statements, e.g. `{sites[0]}`")
    lines.append("")
    for (code, label), items in sorted(refused.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"## {code} / {label} ({len(items)})")
        for where, text in items[: args.samples]:
            lines.append(f"- `{where}` {text}")
        lines.append("")
    report = "\n".join(lines)
    if args.out:
        Path(args.out).write_text(report + "\n", encoding="utf-8")
    print("\n".join(lines[:12 + len(refused)]))
    cnx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
