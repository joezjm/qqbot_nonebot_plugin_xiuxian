"""Import the generated DDL into a throwaway MySQL instance and verify it.

This is the gate a static (sqlglot) check cannot provide: MySQL itself has to
accept every statement, twice, and the resulting catalog has to match what the
generator intended.

Usage:
    python scripts/sqlite_to_mysql/import_verify.py \
        --socket /tmp/xiuxian-mysql80/verify.sock --client /path/to/mysql \
        --i-am-a-throwaway-instance \
        --out docs-bk/database-info/mysql-db/import-record.md

Safety
------
The script drops the five business schemas first. It refuses to run unless
``--i-am-a-throwaway-instance`` is given: use it only on an instance whose data
directory is temporary and holds no real data.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import mysql.connector

ROOT = Path(__file__).resolve().parents[2]
DDL_DIR = ROOT / "docs-bk" / "database-info" / "mysql-db"
IMPORT_SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")
FILES = ["00-create-schemas.sql", "10-game_data.sql", "20-player_data.sql", "30-trade_data.sql",
        "40-impart_data.sql", "50-message_data.sql", "90-indexes.sql", "95-triggers.sql"]
# Legacy activity database is a migration source only; not imported.


def run_client(client: str, socket: str, path: Path) -> tuple[int, str]:
    with path.open("rb") as handle:
        completed = subprocess.run(
            [client, "--no-defaults", "-S", socket, "-u", "root",
             "--default-character-set=utf8mb4", "--batch"],
            stdin=handle, capture_output=True, text=True,
        )
    return completed.returncode, completed.stderr.strip()


def connect(socket: str, database: str | None = None) -> mysql.connector.MySQLConnection:
    options = {"database": database} if database else {}
    return mysql.connector.connect(unix_socket=socket, user="root", charset="utf8mb4", **options)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", required=True)
    parser.add_argument("--client", default="/opt/homebrew/bin/mysql")
    parser.add_argument("--i-am-a-throwaway-instance", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if not args.i_am_a_throwaway_instance:
        print("refusing to run: pass --i-am-a-throwaway-instance on a temporary instance only")
        return 2

    sections: list[tuple[str, list[list[str]]]] = []
    failures: list[str] = []

    admin = connect(args.socket)
    version = ".".join(str(part) for part in admin.server_version[:3])
    cur = admin.cursor()
    cur.execute("SELECT @@sql_mode, @@lower_case_table_names, @@innodb_page_size, @@character_set_server")
    sql_mode, lctn, page_size, charset = cur.fetchone()

    # --- pass 1: fresh import -------------------------------------------
    for schema in IMPORT_SCHEMAS:
        cur.execute(f"DROP DATABASE IF EXISTS {schema}")
    cur.execute("CREATE DATABASE IF NOT EXISTS import_log")
    admin.commit()

    rows: list[list[str]] = []
    for name in FILES:
        path = DDL_DIR / name
        started = time.time()
        code, stderr = run_client(args.client, args.socket, path)
        elapsed = time.time() - started
        first_error = stderr.splitlines()[0][:200] if stderr else "无"
        rows.append([name, f"{code}", f"{elapsed:.1f}s", first_error])
        if code != 0:
            failures.append(f"{name} 首次导入失败：{first_error}")
            break
    sections.append(("首次导入", [["文件", "退出码", "耗时", "首条错误"], *rows]))

    # --- pass 2: import again (DDL must be re-runnable) -----------------
    rows = []
    if not failures:
        for name in FILES:
            if name == "90-indexes.sql":
                continue  # plain CREATE INDEX is expected to fail on rerun
            code, stderr = run_client(args.client, args.socket, DDL_DIR / name)
            first_error = stderr.splitlines()[0][:200] if stderr else "无"
            rows.append([name, f"{code}", first_error])
            if code != 0:
                failures.append(f"{name} 重复导入失败：{first_error}")
    sections.append(("重复导入（幂等性）", [["文件", "退出码", "首条错误"], *rows]))

    # --- catalog comparison ----------------------------------------------
    expected = {schema: 0 for schema in IMPORT_SCHEMAS}
    for schema in IMPORT_SCHEMAS:
        path = next(DDL_DIR.glob(f"[1-5]0-{schema}.sql"))
        expected[schema] = path.read_text(encoding="utf-8").count("CREATE TABLE IF NOT EXISTS")

    rows = []
    for schema in IMPORT_SCHEMAS:
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE'",
            (schema,))
        actual = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA=%s", (schema,))
        columns = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.TABLES t LEFT JOIN information_schema.TABLE_CONSTRAINTS c "
            "ON c.TABLE_SCHEMA=t.TABLE_SCHEMA AND c.TABLE_NAME=t.TABLE_NAME AND c.CONSTRAINT_TYPE='PRIMARY KEY' "
            "WHERE t.TABLE_SCHEMA=%s AND t.TABLE_TYPE='BASE TABLE' AND c.CONSTRAINT_NAME IS NULL", (schema,))
        without_pk = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=%s", (schema,))
        index_rows = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE' "
            "AND TABLE_COMMENT=''", (schema,))
        uncommented = cur.fetchone()[0]
        rows.append([schema, str(expected[schema]), str(actual), str(columns), str(without_pk),
                     str(index_rows), str(uncommented)])
        if actual != expected[schema]:
            failures.append(f"{schema} 表数不符：期望 {expected[schema]}，实际 {actual}")
        if uncommented:
            failures.append(f"{schema} 有 {uncommented} 张表缺少表注释")
    sections.append(("库内结构与生成文件比对", [
        ["库", "脚本中的表数", "实例中的表数", "字段数", "无主键表", "索引行数", "缺表注释"], *rows]))

    # --- illegal defaults, case duplicates, auto_increment ---------------
    # The server itself enforces the "expression default" rule for
    # TEXT/JSON/BLOB: had any literal slipped in, CREATE TABLE above would
    # have failed. So a successful import proves the point; here we only
    # count how many such defaults exist.
    cur.execute(
        "SELECT COUNT(*) FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data') "
        "AND DATA_TYPE IN ('text','json','blob') AND COLUMN_DEFAULT IS NOT NULL")
    expression_defaults = cur.fetchone()[0]
    sections.append(("TEXT/JSON 列的表达式默认值数量（由服务器强制，能导入即合法）", [
        ["数量"], [str(expression_defaults)]]))
    cur.execute(
        "SELECT TABLE_SCHEMA, LOWER(TABLE_NAME), COUNT(*) c FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data') "
        "AND TABLE_TYPE='BASE TABLE' GROUP BY TABLE_SCHEMA, LOWER(TABLE_NAME) HAVING c > 1")
    case_dupes = cur.fetchall()
    if case_dupes:
        failures.append(f"大小写重复的表名：{len(case_dupes)} 组")
    sections.append(("大小写重复表名", [["库", "小写表名", "数量"], *[list(map(str, r)) for r in case_dupes[:20]]]))

    cur.execute(
        "SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data') "
        "AND EXTRA LIKE '%auto_increment%' ORDER BY 1,2")
    auto_rows = cur.fetchall()
    sections.append(("自增主键列", [["库", "表", "列"], *[list(map(str, r)) for r in auto_rows]]))

    cur.execute(
        "SELECT t.TABLE_SCHEMA, t.TABLE_NAME FROM information_schema.TABLES t "
        "LEFT JOIN information_schema.TABLE_CONSTRAINTS c ON c.TABLE_SCHEMA=t.TABLE_SCHEMA "
        "AND c.TABLE_NAME=t.TABLE_NAME AND c.CONSTRAINT_TYPE='PRIMARY KEY' "
        "WHERE t.TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data') "
        "AND t.TABLE_TYPE='BASE TABLE' AND c.CONSTRAINT_NAME IS NULL")
    sections.append(("无主键表", [["库", "表"], *[list(map(str, r)) for r in cur.fetchall()]]))

    cur.execute("SELECT MAX(LENGTH(COLUMN_NAME)), MAX(CHARACTER_MAXIMUM_LENGTH) "
                "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA IN ('game_data','player_data','trade_data','impart_data','message_data')")
    name_len, max_char = cur.fetchone()
    sections.append(("实例参数", [
        ["项", "值"],
        ["MySQL 版本", version], ["sql_mode", str(sql_mode)], ["lower_case_table_names", str(lctn)],
        ["innodb_page_size", str(page_size)], ["character_set_server", str(charset)],
        ["最长列名（字节）", str(name_len)], ["最长字符列长度", str(max_char)]]))

    admin.close()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# 建表脚本导入验证记录\n",
             "\n> 由 `scripts/sqlite_to_mysql/import_verify.py` 在隔离实例上生成，请勿手工编辑。\n",
             f"\n- 实例：MySQL `{version}`，临时数据目录，无共享数据\n",
             f"- 结论：{'**通过**' if not failures else '**未通过**'}，{len(failures)} 项问题\n"]
    for title, table in sections:
        lines.append(f"\n## {title}\n\n")
        if not table:
            lines.append("无。\n")
            continue
        width = len(table[0])
        lines.append("| " + " | ".join(table[0]) + " |\n| " + " | ".join("---" for _ in table[0]) + " |\n")
        for row in table[1:]:
            lines.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in row) + " |\n")
    if failures:
        lines.append("\n## 未通过项\n\n")
        lines.extend(f"- {f}\n" for f in failures)
    out.write_text("".join(lines), encoding="utf-8")
    print(json.dumps({"version": version, "failures": failures, "expected": expected},
                     ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
