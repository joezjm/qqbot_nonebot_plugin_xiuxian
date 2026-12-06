"""Step 0 of the SQLite -> MySQL plan: verify the technical assumptions on a
real, isolated MySQL instance before any production code is changed.

Usage:
    python scripts/sqlite_to_mysql/step0_verify.py --socket /path/mysql.sock \
        --out docs-bk/database-info/mysql-db/step0-record.md

The script owns the ``step0_verify`` database and drops it at the end. Run it
only against a throwaway instance (no shared server, no real data).
"""

from __future__ import annotations

import argparse
import json
import socket
import time
from pathlib import Path

import mysql.connector
from mysql.connector import errorcode

DB = "step0_verify"


class Case:
    """One verification: run it, record what happened, compare with assumption."""

    def __init__(self, group: str, name: str, assumption: str, expect: object):
        self.group, self.name, self.assumption, self.expect = group, name, assumption, expect
        self.ok: bool | None = None
        self.actual: object = None
        self.error: str = ""

    def run(self, fn) -> None:
        try:
            self.actual = fn()
            self.ok = _norm(self.actual) == _norm(self.expect)
        except mysql.connector.Error as exc:
            self.error = f"MySQL {exc.errno}: {exc.msg}"
            self.actual = f"error {exc.errno}"
            self.ok = self.expect == f"error {exc.errno}"
        except Exception as exc:  # noqa: BLE001 - a failed assumption is the result
            self.error = f"{type(exc).__name__}: {exc}"
            self.actual = "exception"
            self.ok = False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket", default="/tmp/xiuxian-mysql-step0/mysql.sock")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    def connect(with_database: bool = True):
        """Later connections select the database; the first one cannot, because
        the script drops its databases when it finishes."""
        options = {"database": DB} if with_database else {}
        return mysql.connector.connect(
            unix_socket=args.socket, user="root", charset="utf8mb4", autocommit=False, **options
        )

    admin = connect(with_database=False)
    cur = admin.cursor()
    cur.execute(f"DROP DATABASE IF EXISTS {DB}")
    cur.execute(f"DROP DATABASE IF EXISTS {DB}_b")
    cur.execute(f"CREATE DATABASE {DB} CHARACTER SET utf8mb4")
    cur.execute(f"CREATE DATABASE {DB}_b CHARACTER SET utf8mb4")
    cur.execute(f"USE {DB}")
    cur.execute(
        "CREATE TABLE t (id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, k VARCHAR(64) NOT NULL, "
        "n DECIMAL(65,0) NOT NULL DEFAULT 0, note TEXT, s VARCHAR(32) NOT NULL DEFAULT 'pending', "
        "created DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6), UNIQUE KEY uk_k (k)) ENGINE=InnoDB"
    )
    cur.execute("CREATE TABLE t2 (id BIGINT PRIMARY KEY AUTO_INCREMENT, v INT) ENGINE=InnoDB")
    cur.execute(f"CREATE TABLE {DB}_b.child (id BIGINT PRIMARY KEY AUTO_INCREMENT, v INT) ENGINE=InnoDB")
    admin.commit()
    server_version = ".".join(str(part) for part in admin.server_version[:3])

    plain = admin.cursor()  # used for DDL and connection-level statements

    def prepared(sql, params=(), connection=None):
        c = (connection or admin).cursor(prepared=True)
        c.execute(sql, params)
        return c

    def rows(sql, params=()):
        c = prepared(sql, params)
        out = c.fetchall()
        c.close()
        return [tuple(row) for row in out]

    def cleanup():
        plain.execute("DELETE FROM t2")
        plain.execute(f"DELETE FROM {DB}_b.child")
        admin.commit()

    cases: list[Case] = []

    def add(group, name, assumption, expect):
        c = Case(group, name, assumption, expect)
        cases.append(c)
        return c

    # --- D1: prepared cursor, qmark, literal % -------------------------
    plain.execute("INSERT INTO t (k) VALUES ('a-b') ON DUPLICATE KEY UPDATE n = 0")
    admin.commit()
    add("D1 占位符", "字面 % 与 ? 共存", "prepared cursor 绑定 ?，SQL 里的 % 不需要写成 %%", [("a%", "2024")]).run(
        lambda: rows("SELECT 'a%', DATE_FORMAT(?, '%Y')", ("2024-04-05",))
    )
    add("D1 占位符", "LIKE 含 % 的参数值", "参数值里的 % 由驱动处理", [(1,)]).run(
        lambda: rows("SELECT k LIKE ? FROM t WHERE k = ?", ("%a%", "a-b"))
    )
    add("D1 占位符", "不带参数的语句含 %", "无参数执行时不做格式化，% 原样保留", [("a%",)]).run(
        lambda: rows("SELECT 'a%'")
    )
    add("D1 占位符", "参数类型 None/int/str", "None->NULL，整数原样", [(None, 7, "x")]).run(
        lambda: rows("SELECT ?, ?, ?", (None, 7, "x"))
    )
    add("D1 占位符", "同一条语句重复使用?", "参数个数不符时驱动报错", "error 1210").run(
        lambda: rows("SELECT ? + ?", (1,))
    )
    add("D1 占位符", "问号出现在注释里", "prepared 不会把注释里的 ? 当占位符", [(3,)]).run(
        lambda: rows("SELECT 1 /* ? */ + 2 -- ?\n")
    )

    # --- D9: INSERT IGNORE ----------------------------------------------
    plain.execute("DELETE FROM t")
    admin.commit()

    def insert_ignore_twice():
        # Warnings belong to the last statement; read them before anything else runs.
        c = prepared("INSERT IGNORE INTO t (k) VALUES (?)", ("dup",))
        first = c.rowcount
        c.close()
        plain.execute("SHOW WARNINGS")
        warn_first = sorted({row[1] for row in plain.fetchall()})
        c = prepared("INSERT IGNORE INTO t (k) VALUES (?)", ("dup",))
        second = c.rowcount
        c.close()
        plain.execute("SHOW WARNINGS")
        shown = sorted({row[1] for row in plain.fetchall()})
        admin.commit()
        return (first, second, warn_first, shown)

    add("D9 INSERT IGNORE", "重复键", "首次 1 行；重复 0 行不抛异常，紧跟 SHOW WARNINGS 可读到 1062 警告", (1, 0, [], [1062])).run(
        insert_ignore_twice
    )

    def insert_ignore_overflow():
        """An out-of-range value must never reach the server; see what happens if it does."""
        outcome = "no exception"
        try:
            c = prepared("INSERT IGNORE INTO t (k, n) VALUES (?, ?)", ("big", 10 ** 66))
            c.close()
            admin.commit()
        except Exception as exc:  # noqa: BLE001 - the exception type is the finding
            outcome = type(exc).__name__
        probe = connect()
        pc = probe.cursor()
        pc.execute("SELECT COUNT(*), COALESCE(MAX(n), 0) FROM t WHERE k = 'big'")
        count, stored = pc.fetchone()
        pc.close()
        probe.close()
        try:
            admin.rollback()
            plain.execute("DELETE FROM t WHERE k = 'big'")
            admin.commit()
        except mysql.connector.Error:
            pass
        return (outcome, int(count), int(stored))

    add("D9 INSERT IGNORE", "数值超出 DECIMAL(65,0)", "超范围值经 prepared cursor 发出时驱动抛 SystemError，行未写入；必须在客户端拦截", (
        "SystemError", 0, 0)).run(insert_ignore_overflow)

    def insert_plain_overflow():
        c = admin.cursor()
        c.execute("INSERT INTO t (k, n) VALUES (%s, %s)", ("big2", 10 ** 66))
        admin.commit()

    add("DECIMAL", "普通 INSERT 超出范围", "严格模式报 1264，事务不会静默截断", "error 1264").run(
        insert_plain_overflow
    )

    def decimal_exact():
        c = admin.cursor()
        c.execute("INSERT INTO t (k, n) VALUES ('exact', %s)", (10 ** 65 - 1,))
        c.execute("SELECT n + 1 = n FROM t WHERE k = 'exact'")
        out = c.fetchone()
        c.close()
        admin.commit()
        plain.execute("DELETE FROM t WHERE k = 'exact'")
        admin.commit()
        return (str(out[0]), type(out).__name__)

    add("DECIMAL", "65 位整数精确存取", "DECIMAL(65,0) 存 65 位整数不丢精度（n+1 不等于 n）", ("0", "tuple")).run(decimal_exact)

    # --- D10: ON DUPLICATE KEY UPDATE ------------------------------------
    plain.execute("DELETE FROM t2")
    admin.commit()

    def on_duplicate():
        plain.execute("DELETE FROM t2")
        admin.commit()
        out = []
        for _ in range(3):
            c = prepared("INSERT INTO t2 (id, v) VALUES (1, ?) ON DUPLICATE KEY UPDATE v = ?", (10, 20))
            out.append(c.rowcount)
            c.close()
            admin.commit()
        return tuple(out)

    add("D10 ON DUPLICATE", "受影响行数", "插入 1，更新 2，值未变 0 —— 与 SQLite rowcount 语义不同", (1, 2, 0)).run(on_duplicate)

    # --- D6: named locks --------------------------------------------------
    def get_lock():
        a = connect()
        b = connect()
        try:
            ca, cb = a.cursor(), b.cursor()
            ca.execute("SELECT GET_LOCK('xiuxian:lock', 0)")
            held = ca.fetchone()[0]
            cb.execute("SELECT GET_LOCK('xiuxian:lock', 0)")
            blocked = cb.fetchone()[0]
            ca.execute("SELECT GET_LOCK('xiuxian:lock', 0)")
            reentrant = ca.fetchone()[0]
            ca.execute("START TRANSACTION")
            ca.execute("SELECT COUNT(*) FROM t2")
            ca.fetchone()
            a.commit()
            cb.execute("SELECT GET_LOCK('xiuxian:lock', 0)")
            after_commit = cb.fetchone()[0]
            ca.execute("SELECT RELEASE_LOCK('xiuxian:lock')")
            first_release = ca.fetchone()[0]
            cb.execute("SELECT GET_LOCK('xiuxian:lock', 0)")
            after_one_release = cb.fetchone()[0]
            ca.execute("SELECT RELEASE_LOCK('xiuxian:lock')")
            started = time.time()
            cb.execute("SELECT GET_LOCK('xiuxian:lock', 1)")
            waited = time.time() - started
            final = cb.fetchone()[0]
            return (held, blocked, reentrant, after_commit, first_release, after_one_release, round(waited, 1))
        finally:
            a.close()
            b.close()

    add("D6 命名锁", "持有/阻塞/重入/提交后", "同会话可重入；事务提交不释放；释放需与获取次数一致", (1, 0, 1, 0, 1, 0, 0.0)).run(get_lock)

    def lock_released_on_disconnect():
        a = connect()
        b = connect()
        ca = a.cursor()
        ca.execute("SELECT GET_LOCK('xiuxian:lock2', 0)")
        ca.fetchone()
        a.close()
        cb = b.cursor()
        cb.execute("SELECT GET_LOCK('xiuxian:lock2', 0)")
        out = cb.fetchone()[0]
        b.close()
        return out

    add("D6 命名锁", "连接断开", "连接关闭后锁自动释放", 1).run(lock_released_on_disconnect)

    # --- D7: cross-schema transaction & D14: DDL implicit commit ---------
    def cross_schema_rollback():
        plain.execute(f"DELETE FROM {DB}_b.child")
        admin.commit()
        plain.execute("DELETE FROM t2")
        admin.commit()
        try:
            plain.execute("START TRANSACTION")
            plain.execute("INSERT INTO t2 (v) VALUES (1)")
            plain.execute(f"INSERT INTO {DB}_b.child (v) VALUES (1)")
            raise RuntimeError("simulated failure")
        except RuntimeError:
            admin.rollback()
        left = rows("SELECT COUNT(*) FROM t2")[0][0]
        right = rows(f"SELECT COUNT(*) FROM {DB}_b.child")[0][0]
        return (left, right)

    add("D7 跨库", "单事务跨 schema 回滚", "两个库的写入一起回滚", (0, 0)).run(cross_schema_rollback)

    def ddl_implicit_commit():
        plain.execute("DELETE FROM t2")
        admin.commit()
        plain.execute("START TRANSACTION")
        plain.execute("INSERT INTO t2 (v) VALUES (5)")
        plain.execute(f"CREATE TABLE IF NOT EXISTS {DB}.ddl_probe (id INT PRIMARY KEY)")
        admin.rollback()
        kept = rows("SELECT COUNT(*) FROM t2")[0][0]
        plain.execute(f"DROP TABLE {DB}.ddl_probe")
        return kept

    add("D14 DDL", "事务内建表后回滚", "CREATE TABLE 隐式提交，之前的写入不会被回滚", 1).run(ddl_implicit_commit)

    def savepoint_around_ddl():
        plain.execute("DELETE FROM t2")
        admin.commit()
        plain.execute("START TRANSACTION")
        plain.execute("INSERT INTO t2 (v) VALUES (1)")
        plain.execute("SAVEPOINT sp1")
        plain.execute("INSERT INTO t2 (v) VALUES (2)")
        plain.execute(f"CREATE TABLE {DB}.ddl_probe2 (id INT PRIMARY KEY)")
        code = 0
        try:
            plain.execute("RELEASE SAVEPOINT sp1")
        except mysql.connector.Error as exc:
            code = exc.errno
        try:
            admin.rollback()
        except mysql.connector.Error:
            pass
        probe = connect()
        kept = rows("SELECT COUNT(*) FROM t2")[0][0]
        probe.close()
        plain.execute(f"DROP TABLE IF EXISTS {DB}.ddl_probe2")
        return (code, kept)

    add("D14 DDL", "savepoint 内建表", "建表使已有 savepoint 失效（1305），随后回滚无效，两条写入都保留了下来", (1305, 2)).run(savepoint_around_ddl)

    # --- D15/D16: identifiers, collation, index length --------------------
    def case_insensitive_table():
        plain.execute(f"CREATE TABLE {DB}.CaseProbe (id INT PRIMARY KEY)")
        plain.execute(f"INSERT INTO {DB}.caseprobe VALUES (1)")
        admin.commit()
        try:
            return rows("SELECT COUNT(*) FROM caseprobe")[0][0]
        finally:
            plain.execute(f"DROP TABLE {DB}.CaseProbe")
            admin.commit()

    add("D15 表名大小写", "建为 CaseProbe 后用 caseprobe 查询", "lower_case_table_names=2 时表名比较不区分大小写（与 SQLite 一致）", 1).run(case_insensitive_table)

    def collation_equality():
        return rows("SELECT 'Operation-ABC' = 'operation-abc', 'a' = 'A', BINARY 'Operation-ABC' = BINARY 'operation-abc'")[0]

    add("D16 幂等键比较", "默认排序规则下的大小写", "utf8mb4_0900_ai_ci 不区分大小写；BINARY 区分", (1, 1, 0)).run(collation_equality)

    def five_varchar_key():
        try:
            plain.execute(
                f"CREATE TABLE {DB}.wide (a VARCHAR(191), b VARCHAR(191), c VARCHAR(191), d VARCHAR(191), "
                "e VARCHAR(191), PRIMARY KEY (a, b, c, d, e)) ENGINE=InnoDB"
            )
            admin.commit()
            plain.execute(f"DROP TABLE {DB}.wide")
            return "created"
        finally:
            admin.commit()

    add("索引长度", "5 列 VARCHAR(191) 复合主键", "默认 16KB 页上限 3072 字节，3820 字节的键建不起来", "error 1071").run(five_varchar_key)

    def four_varchar_key():
        plain.execute(
            f"CREATE TABLE {DB}.wide2 (a VARCHAR(191), b VARCHAR(191), c VARCHAR(191), PRIMARY KEY (a, b, c)) ENGINE=InnoDB"
        )
        admin.commit()
        plain.execute(f"DROP TABLE {DB}.wide2")
        return "created"

    add("索引长度", "3 列 VARCHAR(191) 复合主键", "2292 字节，在限制之内", "created").run(four_varchar_key)

    # --- defaults on TEXT/JSON --------------------------------------------
    def text_literal_default():
        plain.execute(f"CREATE TABLE {DB}.d1 (s TEXT NOT NULL DEFAULT 'pending')")
        return "created"

    add("默认值", "TEXT 字面量默认值", "MySQL 要求 TEXT 默认值写成表达式", "error 1101").run(text_literal_default)

    def text_expression_default():
        plain.execute(f"CREATE TABLE {DB}.d2 (s TEXT NOT NULL DEFAULT ('pending'))")
        plain.execute(f"DROP TABLE {DB}.d2")
        return "created"

    add("默认值", "TEXT 表达式默认值", "DEFAULT ('...') 可用", "created").run(text_expression_default)

    def varchar_default():
        plain.execute(f"CREATE TABLE {DB}.d3 (s VARCHAR(32) NOT NULL DEFAULT 'pending')")
        plain.execute(f"DROP TABLE {DB}.d3")
        return "created"

    add("默认值", "VARCHAR 字面量默认值", "收窄为 VARCHAR 后字面量默认值合法", "created").run(varchar_default)

    def empty_string_into_datetime():
        c = admin.cursor()
        c.execute("INSERT INTO t (k, created) VALUES ('dt', %s)", ("",))
        admin.commit()

    add("时间", "空字符串写入 DATETIME(6)", "严格模式拒绝空串时间（SQLite 里合法）", "error 1292").run(empty_string_into_datetime)

    # --- indexes -----------------------------------------------------------
    def create_index_if_not_exists():
        plain.execute(f"CREATE INDEX IF NOT EXISTS idx_k ON t (k)")

    add("索引", "CREATE INDEX IF NOT EXISTS", "MySQL 不支持 IF NOT EXISTS 用于索引", "error 1064").run(create_index_if_not_exists)

    def partial_unique_index():
        plain.execute(f"CREATE UNIQUE INDEX uk_part ON t (s) WHERE s <> 'x'")

    add("索引", "带 WHERE 的部分索引", "MySQL 不支持部分索引", "error 1064").run(partial_unique_index)

    def function_index():
        plain.execute(f"CREATE INDEX idx_fn ON t ((CAST(n AS CHAR)))")
        plain.execute(f"DROP INDEX idx_fn ON t")
        return "created"

    add("索引", "函数索引", "表达式索引需写成 ((expr))", "created").run(function_index)

    # --- generated ids -----------------------------------------------------
    def last_insert_id():
        c = admin.cursor()
        c.execute("INSERT INTO t2 (v) VALUES (100)")
        out = (c.lastrowid, rows("SELECT LAST_INSERT_ID()")[0][0])
        c.close()
        admin.commit()
        return out

    add("自增 ID", "cursor.lastrowid", "驱动 lastrowid 与 LAST_INSERT_ID() 一致且是正整数", "match").run(last_insert_id)

    def skip_locked():
        return rows("SELECT id FROM t2 ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED")

    add("行锁", "FOR UPDATE SKIP LOCKED", "MySQL 原生支持该子句（SQLite 兼容层会把它删掉）", "ok").run(lambda: skip_locked() and "ok")
    admin.commit()

    # --- finalize ---------------------------------------------------------
    plain.execute(f"DROP DATABASE {DB}")
    plain.execute(f"DROP DATABASE {DB}_b")
    admin.commit()
    admin.close()

    for c in cases:
        if c.name == "cursor.lastrowid" and isinstance(c.actual, tuple):
            lid, fn = c.actual
            c.ok = isinstance(lid, int) and lid == fn and lid > 0
            c.actual = f"lastrowid={lid}, LAST_INSERT_ID()={fn}"
    summary = {"total": len(cases), "passed": sum(1 for c in cases if c.ok), "failed": sum(1 for c in cases if c.ok is False)}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 第 0 步技术验证记录\n",
        "\n> 由 `scripts/sqlite_to_mysql/step0_verify.py` 在隔离实例上生成，请勿手工编辑。\n",
        f"\n- 实例：MySQL `{server_version}`，本机临时目录，无共享数据\n",
        f"- 结果：{summary['passed']} / {summary['total']} 项符合预期，{summary['failed']} 项不符\n",
        "\n| 决策 | 验证项 | 假设 | 实测 | 结论 |\n| --- | --- | --- | --- | --- |\n",
    ]
    for c in cases:
        actual = c.error or json.dumps(c.actual, ensure_ascii=False, default=str)
        lines.append(f"| {c.group} | {c.name} | {c.assumption} | {actual} | {'符合' if c.ok else '**不符**'} |\n")
    out.write_text("".join(lines), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for c in cases:
        if not c.ok:
            print(f"FAIL {c.group} / {c.name}: expected {c.expect!r}, got {c.error or c.actual!r}")
    return 0 if summary["failed"] == 0 else 1


def _norm(value):
    """Compare results by their printed form (ints vs strings, Decimal vs int)."""
    return json.dumps(value, ensure_ascii=False, default=str, sort_keys=True)


def _warn_codes(warnings):
    return sorted({w[1] for w in (warnings or [])})



if __name__ == "__main__":
    raise SystemExit(main())
