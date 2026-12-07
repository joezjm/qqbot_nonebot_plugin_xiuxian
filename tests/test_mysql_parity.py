"""The SQLite-compatibility layer must not change what a statement means.

Each test runs the *same* SQL twice: on SQLite through the real unit of work,
and on MySQL through the same unit of work with the rewrite layer. Rows,
affected-row counts and errors have to agree.

Skipped unless ``XIUXIAN_TEST_MYSQL_SOCKET`` / ``XIUXIAN_TEST_MYSQL_HOST``
points at a throwaway server; reuses the environment of test_mysql_uow.py.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from tests.test_mysql_uow import SUPPORTED, _MySQLEnv

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import apply_ddl, close_pool
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork

SQLITE_DDL = [
    "CREATE TABLE t (id INTEGER PRIMARY KEY, k TEXT NOT NULL UNIQUE, stone TEXT, exp TEXT, note TEXT, n INTEGER NOT NULL DEFAULT 0)",
]
MYSQL_DDL = [
    "CREATE TABLE t (id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, k VARCHAR(64) NOT NULL, stone DECIMAL(65,0), "
    "exp DECIMAL(65,0), note TEXT, n BIGINT NOT NULL DEFAULT 0, UNIQUE KEY uk_k (k))",
]
SEED = [
    ("INSERT INTO t (k, stone, exp, note, n) VALUES (?, xiuxian_int_store(?, 'stone', 'actor'), ?, ?, ?)",
     [("alice", 1000, 2 ** 70, "first", 3)]),
    ("INSERT INTO t (k, stone, exp) VALUES (?, xiuxian_int_store(?, 'stone', 'actor'), ?)",
     [("bob", 2 ** 70 + 7, 5)]),
    ("INSERT INTO t (k, stone, exp) VALUES (?, xiuxian_int_store(?, 'stone', 'actor'), ?)",
     [("carol", -12, 0)]),
]


def text(value) -> str:
    """A value as text, whatever the storage: SQLite keeps oversized exact
    integers as ASCII bytes, MySQL as exact decimals."""
    if value is None:
        return ""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).decode("ascii")
    return str(value)


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class ParityTests(_MySQLEnv):
    def setUp(self) -> None:
        super().setUp()
        self.sqlite_db = str(Path(self.directory.name) / "parity.db")
        apply_ddl(self.db_a, MYSQL_DDL)
        self._reset()

    def _reset(self) -> None:
        self._on("sqlite")
        with DatabaseUnitOfWork(self.sqlite_db) as uow:
            uow.execute("DROP TABLE IF EXISTS t")
            for statement in SQLITE_DDL:
                uow.execute(statement)
            for sql, params in SEED:
                uow.executemany(sql, params)
        self._on("mysql")
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("DELETE FROM t")
            for sql, params in SEED:
                uow.executemany(sql, params)

    def _on(self, backend: str) -> None:
        os.environ["XIUXIAN_DB_BACKEND"] = backend
        db_backend.set_dialect(backend)

    def run_both(self, sql: str, params=(), *, reset: bool = False) -> tuple:
        """``(sqlite outcome, mysql outcome)``; an outcome is rows+count or an error."""
        if reset:
            self._reset()
        outcomes = []
        for backend in (True, False):
            self._on("sqlite" if backend else "mysql")
            try:
                with DatabaseUnitOfWork(self.sqlite_db if backend else self.db_a) as uow:
                    cursor = uow.execute(sql, params)
                    rows = [tuple(text(v) for v in row) for row in cursor.fetchall()] if cursor.description or True else []
                    outcomes.append(("rows", rows, cursor.rowcount))
            except Exception as exc:  # noqa: BLE001 - errors are part of the contract
                outcomes.append(("error", type(exc).__name__))
        self._on("mysql")
        return outcomes[0], outcomes[1]

    def assert_same(self, sql: str, params=(), *, reset: bool = True) -> list:
        sqlite_outcome, mysql_outcome = self.run_both(sql, params, reset=reset)
        self.assertEqual(
            sqlite_outcome[0], mysql_outcome[0], f"kinds differ for {sql}:\n{sqlite_outcome}\n{mysql_outcome}"
        )
        if sqlite_outcome[0] == "error":
            # Both refuse; the exception classes differ by design.
            self.assertEqual(sqlite_outcome, ("error", sqlite_outcome[1]))
            self.assertEqual(mysql_outcome, ("error", mysql_outcome[1]))
            return []
        self.assertEqual(sqlite_outcome[1], mysql_outcome[1], f"rows differ for {sql}")
        self.assertEqual(sqlite_outcome[2], mysql_outcome[2], f"affected rows differ for {sql}")
        return [list(map(str, row)) for row in sqlite_outcome[1]]

    def state(self, reset: bool = False) -> dict:
        if reset:
            self._reset()
        out = {}
        for backend, database in (("sqlite", self.sqlite_db), ("mysql", self.db_a)):
            self._on(backend)
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                out[backend] = {row["k"]: (text(row["stone"]), text(row["exp"]), text(row["n"]), text(row["note"])) for row in uow.query_all("SELECT k, stone, exp, n, note FROM t ORDER BY k")}
        self._on("mysql")
        self.assertEqual(out["sqlite"], out["mysql"], "stored state differs")
        return out["sqlite"]

    # -- exact arithmetic ---------------------------------------------------

    def test_add_sub_and_compare_beyond_int64(self) -> None:
        big = 2 ** 70 + 12345
        rows = self.assert_same(
            "SELECT xiuxian_int_add(exp, ?) AS s, xiuxian_int_sub(exp, ?) AS d, "
            "xiuxian_int_add(xiuxian_int_sub(exp, ?, 'exp', 'actor'), ?, 'exp', 'actor') AS s2, "
            "xiuxian_int_cmp(exp, ?, 1, 'exp', 'actor') AS cmp, xiuxian_int_text(exp) AS txt, "
            "xiuxian_int_abs(xiuxian_int_sub(?, exp)) AS ab "
            "FROM t WHERE k = ?",
            (big, big, 5, 7, big, big, "bob"),
        )
        exp = 5  # bob's exp in the seed
        self.assertEqual(rows, [[str(exp + big), str(exp - big), str(exp - 5 + 7), "-1", str(exp), str(big - exp)]])

    def test_null_counts_as_zero_and_compare_forms(self) -> None:
        rows = self.assert_same(
            "SELECT xiuxian_int_add(stone, 1) AS a, xiuxian_int_cmp(stone, 0) AS c2, xiuxian_int_cmp(stone, 0, 1) AS c3, "
            "xiuxian_int_store(stone) AS s FROM t WHERE k = ?",
            ("alice",),
        )
        self.assertEqual(rows, [["1001", "1", "1", "1000"]])
        # bob has no note: a NULL operand counts as zero in arithmetic and storage
        rows = self.assert_same(
            "SELECT xiuxian_int_add(note, 1) AS a, xiuxian_int_sub(note, 1) AS b, xiuxian_int_store(note) AS s "
            "FROM t WHERE k = ?",
            ("bob",), reset=False,
        )
        self.assertEqual(rows, [["1", "-1", "0"]])
        # a bare NULL is distinct: below every number, equal to another NULL
        rows = self.assert_same(
            "SELECT xiuxian_int_cmp(note, 0) AS a, xiuxian_int_cmp(0, note) AS b, xiuxian_int_cmp(note, note) AS c "
            "FROM t WHERE k = ?",
            ("bob",), reset=False,
        )
        self.assertEqual(rows, [["-1", "1", "0"]])

    def test_refusal_keeps_the_reason_on_both(self) -> None:
        """A value that is not an exact integer is a known rejection with the
        same code, reason and subject, whichever database refuses it."""
        seen = []
        for backend, database in (("sqlite", self.sqlite_db), ("mysql", self.db_a)):
            self._on(backend)
            with self.assertRaises(DomainError) as caught:
                with DatabaseUnitOfWork(database) as uow:
                    # alice's note is text, not a number
                    uow.execute("SELECT xiuxian_int_add(note, 1, 'stone', 'u1') FROM t WHERE k = ?", ("alice",))
            seen.append((caught.exception.code, dict(caught.exception.details)))
        self._on("mysql")
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0][1]["reason"], "stone_invalid_numeric_value")
        self.assertEqual(seen[0][1]["subject"], "u1")

    def test_cast_types_mean_the_same_on_both(self) -> None:
        rows = self.assert_same(
            "SELECT CAST(COALESCE(n, 0) AS INTEGER) AS flag, CAST(k AS TEXT) AS label, "
            "CAST(n AS REAL) AS ratio, length(CAST(k AS BLOB)) AS size "
            "FROM t WHERE CAST(COALESCE(n, 0) AS INTEGER) = ? AND k = ?",
            (3, "alice"),
        )
        self.assertEqual(rows, [["3", "alice", "3.0", "5"]])
        # a text literal and an alias named like a type are not casts
        rows = self.assert_same("SELECT 'CAST(1 AS TEXT)' AS text, k AS label FROM t WHERE k = ?", ("bob",), reset=False)
        self.assertEqual(rows, [["CAST(1 AS TEXT)", "bob"]])

    def test_named_parameters_keep_repeats_and_quoted_literals(self) -> None:
        self.assert_same("INSERT INTO t(k,n) VALUES(:key,:amount)", {"key": "named", "amount": 6})
        rows = self.assert_same(
            "SELECT ':key' AS literal, n FROM t WHERE k=:key OR k=:key",
            {"key": "named"}, reset=False,
        )
        self.assertEqual(rows, [[":key", "6"]])

    def test_is_not_keeps_null_safe_change_counts(self) -> None:
        rows = self.assert_same("SELECT k FROM t WHERE note IS NOT ? ORDER BY k", (None,))
        self.assertEqual(rows, [["alice"]])
        rows = self.assert_same("SELECT k FROM t WHERE note IS NOT ? ORDER BY k", ("first",), reset=False)
        self.assertEqual(rows, [["bob"], ["carol"]])
        self.assert_same("INSERT INTO t(k,note) VALUES(?,?)", ("no_note", None), reset=False)
        rows = self.assert_same("SELECT k FROM t WHERE note IS NOT 0 AND k=?", ("no_note",), reset=False)
        self.assertEqual(rows, [["no_note"]])
        rows = self.assert_same("SELECT k FROM t WHERE note IS NOT ? AND k=?", (None, "no_note"), reset=False)
        self.assertEqual(rows, [])

    def test_last_write_count_and_insert_rowid_in_the_same_session(self) -> None:
        for backend, database in (("sqlite", self.sqlite_db), ("mysql", self.db_a)):
            self._on(backend)
            with DatabaseUnitOfWork(database) as uow:
                uow.execute("INSERT INTO t(k,n) VALUES(?,?)", ("inserted", 1))
                changed = uow.query_one("SELECT changes() AS affected")
                self.assertEqual(int(changed["affected"]), 1, backend)
                row = uow.query_one("SELECT last_insert_rowid() AS id")
                self.assertEqual(int(row["id"]), int(uow.query_one(
                    "SELECT id FROM t WHERE k=?", ("inserted",))["id"]))
        self._on("mysql")

    def test_delete_with_limited_derived_table_on_both(self) -> None:
        self.assert_same(
            "DELETE FROM t WHERE k IN (SELECT k FROM (SELECT k FROM t WHERE k<>? ORDER BY k LIMIT 1) AS expired_keys)",
            ("bob",),
        )
        self.assertEqual(set(self.state()), {"bob", "carol"})

    def test_rowid_primary_key_alias_for_sect_directory(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite

        query = (
            "WITH first_sects AS (SELECT MIN(rowid) AS first_rowid FROM sects GROUP BY sect_id) "
            "SELECT s.sect_id FROM first_sects f JOIN sects s ON s.rowid=f.first_rowid"
        )
        converted, _ = rewrite(query)
        self.assertIn("MIN(sect_id)", converted)
        self.assertIn("s.sect_id=f.first_rowid", converted)
        self.assertEqual(converted, rewrite(converted)[0])
        self.assertEqual(rewrite("SELECT MIN(rowid) FROM BuffInfo")[0], "SELECT MIN(id) FROM BuffInfo")

    def test_json_scalars_array_expansion_and_null_safe_binding(self) -> None:
        payload = '{"users":["alice",2],"flag":true,"missing":null}'
        for backend, database in (("sqlite", self.sqlite_db), ("mysql", self.db_a)):
            self._on(backend)
            with DatabaseUnitOfWork(database) as uow:
                uow.execute("UPDATE t SET note=? WHERE k=?", (payload, "alice"))
        self._on("mysql")
        self.assert_same(
            "SELECT json_type(note,'$.users') AS a, json_type(note,'$.users[0]') AS b, "
            "json_type(note,'$.flag') AS c, json_extract(note,'$.users[0]') AS d, "
            "json_extract(note,'$.missing') AS e FROM t WHERE k=?",
            ("alice",), reset=False,
        )
        rows = self.assert_same(
            "SELECT (SELECT group_concat(j.key || ':' || j.type || ':' || CAST(j.value AS TEXT), ',') "
            "FROM json_each(note,'$.users') j) AS members FROM t WHERE k=?",
            ("alice",), reset=False,
        )
        self.assertEqual(rows, [["0:text:alice,1:integer:2"]])
        rows = self.assert_same("SELECT k FROM t WHERE note IS ? ORDER BY k", (None,), reset=False)
        self.assertEqual(rows, [["bob"], ["carol"]])
        # Invalid JSON is excluded before the array-valued function is called.
        rows = self.assert_same(
            "SELECT COUNT(*) AS n FROM t JOIN json_each("
            "CASE WHEN json_valid(t.note) AND json_type(t.note,'$.users')='array' "
            "THEN json_extract(t.note,'$.users') ELSE '[]' END) j",
            reset=False,
        )
        self.assertEqual(rows, [["2"]])

    def test_non_integer_is_refused_on_both(self) -> None:
        self._on("sqlite")
        with DatabaseUnitOfWork(self.sqlite_db) as uow:
            uow.execute("UPDATE t SET exp = ? WHERE k = ?", ("12.5", "bob"))
        self._on("mysql")
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("UPDATE t SET exp = 12 WHERE k = ?", ("bob",))  # exact columns cannot hold 12.5
        sqlite_outcome, mysql_outcome = self.run_both("SELECT xiuxian_int_add(exp, 1) FROM t WHERE k = ?", ("bob",))
        self.assertEqual(sqlite_outcome[0], "error", sqlite_outcome)
        # MySQL refuses a non-integer parameter the same way, even on an exact column.
        self._on("mysql")
        with self.assertRaises(Exception):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("SELECT xiuxian_int_add(?, 1) FROM t WHERE k = ?", ("12.5", "bob"))
        self._reset()

    def test_the_charge_pattern(self) -> None:
        big = 2 ** 70
        self.assert_same(
            "UPDATE t SET stone = xiuxian_int_store(xiuxian_int_sub(COALESCE(stone, 0), ?, 'stone', 'actor')) "
            "WHERE k = ? AND xiuxian_int_cmp(COALESCE(stone, 0), ?, 1, 'stone', 'actor') >= 0",
            (big, "bob", big),
        )
        self.assertEqual(self.state()["bob"][0], "7")
        self.assertEqual(self.state()["alice"][0], "1000")

    def test_charge_is_refused_when_the_balance_is_short(self) -> None:
        self.assert_same(
            "UPDATE t SET stone = xiuxian_int_store(xiuxian_int_sub(COALESCE(stone, 0), ?, 'stone', 'actor')) "
            "WHERE k = ? AND xiuxian_int_cmp(COALESCE(stone, 0), ?, 1, 'stone', 'actor') >= 0",
            (2000, "alice", 2000),
        )
        self.assertEqual(self.state()["alice"][0], "1000")

    def test_sum_and_ordering(self) -> None:
        rows = self.assert_same(
            "SELECT xiuxian_int_sum(stone) AS total, xiuxian_int_sum(stone, 'stone', 'actor') AS total2, "
            "COUNT(*) AS n FROM t"
        )
        self.assertEqual(rows, [[str(1000 + 2 ** 70 + 7 - 12)] * 2 + ["3"]])
        ordered = self.assert_same("SELECT k FROM t ORDER BY xiuxian_int_text(exp) COLLATE xiuxian_integer DESC, k LIMIT 2", reset=False)
        self.assertEqual(ordered, [["alice"], ["bob"]])
        empty = self.assert_same("SELECT xiuxian_int_sum(stone) AS total FROM t WHERE k = ?", ("nobody",), reset=False)
        self.assertEqual(empty, [[""]])  # no rows: NULL, as the SQLite aggregate returns
        nested = self.assert_same("SELECT xiuxian_int_sum(COALESCE(n, 0) + 1, 'n', 'actor') AS total FROM t", reset=False)
        self.assertEqual(nested, [["6"]])
        # SQLite's sort key is a byte string and MySQL's a decimal, so the two
        # are not compared as text; each has to pick the same largest value.
        self._on("sqlite")
        with DatabaseUnitOfWork(self.sqlite_db, read_only=True) as uow:
            key = uow.query_one("SELECT MAX(xiuxian_int_sort_key_compact(exp)) AS top FROM t")["top"]
        self._on("mysql")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            top = uow.query_one("SELECT MAX(xiuxian_int_sort_key_compact(exp)) AS top FROM t")["top"]
        # the key is a sign byte, a 4-byte length and the big-endian magnitude
        self.assertEqual(int.from_bytes(bytes(key)[5:], "big"), 2 ** 70)
        self.assertEqual(int(str(top)), 2 ** 70)

    def test_rewrite_always_terminates_and_never_rewrites_a_type_name(self) -> None:
        """``CAST(x AS DATETIME(6))`` is a type, not SQLite's ``datetime()``; the
        rewrite once turned it into a call again and grew without end."""
        from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_rewrite

        for sql in (
            "SELECT julianday(updated_at) >= julianday(?) FROM t",
            "SELECT (julianday('now')-julianday(?))*1440.0",
            "SELECT CAST(x AS DATETIME(6)), CAST(y AS  DATETIME(6))",
            "SELECT datetime('now'), datetime(created_at)",
        ):
            once, _ = mysql_rewrite.rewrite(sql)
            twice, _ = mysql_rewrite.rewrite(once)
            self.assertEqual(once, twice, f"not stable: {sql}")
            self.assertNotIn("CAST(6 AS", once)
        self.assertEqual(
            mysql_rewrite.rewrite("SELECT CAST(x AS DATETIME(6))")[0], "SELECT CAST(x AS DATETIME(6))"
        )
        # julianday agrees with SQLite for a stored timestamp
        rows = self.assert_same("SELECT julianday(?) - julianday(?) AS days", ("2026-11-12 12:00:00", "2026-11-10 00:00:00"))
        self.assertEqual(rows, [["2.5"]])


    # -- insert forms -------------------------------------------------------

    def test_insert_or_ignore(self) -> None:
        self.assert_same("INSERT OR IGNORE INTO t (k, stone) VALUES (?, xiuxian_int_store(?, 'stone', 'actor'))", ("alice", 5))
        self.assertEqual(self.state()["alice"][0], "1000")

    def test_insert_or_replace(self) -> None:
        self.assert_same("INSERT OR REPLACE INTO t (k, stone) VALUES (?, xiuxian_int_store(?, 'stone', 'actor'))", ("alice", 5))
        self.assertEqual(self.state()["alice"][0], "5")
        self.assertEqual(self.state()["alice"][3], "")

    def test_on_conflict_do_update_counts_one_row(self) -> None:
        self.assert_same(
            "INSERT INTO t (k, stone) VALUES (?, xiuxian_int_store(?, 'stone', 'actor')) "
            "ON CONFLICT(k) DO UPDATE SET stone = xiuxian_int_add(stone, excluded.stone, 'stone', 'actor'), "
            "n = n + 1",
            ("alice", 10 ** 30),
        )
        self.assertEqual(self.state()["alice"][0], str(1000 + 10 ** 30))
        self.assertEqual(self.state()["alice"][2], "4")
        # an insert through the same statement is also one affected row
        self.assert_same(
            "INSERT INTO t (k, stone) VALUES (?, xiuxian_int_store(?, 'stone', 'actor')) "
            "ON CONFLICT(k) DO UPDATE SET stone = excluded.stone",
            ("dave", 7), reset=False,
        )
        self.assertEqual(self.state()["dave"][0], "7")

    def test_update_first_row_through_materialized_same_table_read(self) -> None:
        sql = (
            "UPDATE t SET n=n+? WHERE id=(SELECT id FROM (SELECT id FROM t WHERE k=? "
            "ORDER BY id LIMIT 1) AS first_row) AND n=?"
        )
        self.assert_same(sql, (5, "alice", 3))
        self.assertEqual(self.state()["alice"][2], "8")
        self.assert_same(sql, (5, "alice", 3), reset=False)
        self.assertEqual(self.state()["alice"][2], "8")

    def test_rowid_alias_first_column_with_star(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite

        sql = "SELECT rowid AS first_rowid,* FROM user_xiuxian WHERE user_id=? ORDER BY rowid LIMIT 1"
        converted, _ = rewrite(sql)
        self.assertIn("SELECT id AS first_rowid, user_xiuxian.* FROM user_xiuxian", converted)
        self.assertEqual(converted, rewrite(converted)[0])
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            uow.execute("SELECT id AS first_rowid, t.* FROM t WHERE k=?", ("alice",)).fetchone()

    def test_conditional_upsert_preserves_old_receipt_and_rowcount(self) -> None:
        sql = (
            "INSERT INTO t(k,n,note) VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET "
            "note=excluded.note,n=excluded.n WHERE excluded.n>t.n"
        )
        # An older administrative progress receipt may not overwrite a newer one.
        self.assert_same(sql, ("alice", 2, "stale"))
        self.assertEqual(self.state()["alice"][2:], ("3", "first"))
        # A newer receipt must update both text and numeric fields exactly once.
        self.assert_same(sql, ("alice", 5, "latest"), reset=False)
        self.assertEqual(self.state()["alice"][2:], ("5", "latest"))
        self.assert_same(sql, ("alice", 4, "stale again"), reset=False)
        self.assertEqual(self.state()["alice"][2:], ("5", "latest"))

    def test_conditional_upsert_exact_absolute_progress(self) -> None:
        sql = (
            "INSERT INTO t(k,n,note) VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET "
            "note=excluded.note,n=excluded.n WHERE "
            "xiuxian_int_cmp(xiuxian_int_abs(excluded.n),xiuxian_int_abs(t.n))>0"
        )
        self.assert_same(sql, ("alice", -2, "stale"))
        self.assertEqual(self.state()["alice"][2:], ("3", "first"))
        self.assert_same(sql, ("alice", -5, "newer"), reset=False)
        self.assertEqual(self.state()["alice"][2:], ("-5", "newer"))
        self.assert_same(sql, ("alice", 4, "stale again"), reset=False)
        self.assertEqual(self.state()["alice"][2:], ("-5", "newer"))

    def test_upsert_excluded_quoted_or_unicode_column(self) -> None:
        rows = self.assert_same(
            'INSERT INTO t (k, n) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET n = EXCLUDED."n"',
            ("alice", 9),
        )
        self.assertEqual(self.state()["alice"][2], "9")
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite
        converted, _ = rewrite(
            'INSERT INTO "statistics" ("user_id", "思恋流沙使用") VALUES (?, ?) '
            'ON CONFLICT("user_id") DO UPDATE SET "思恋流沙使用"=EXCLUDED."思恋流沙使用"'
        )
        self.assertIn('VALUES("思恋流沙使用")', converted)
        self.assertNotIn('EXCLUDED.', converted)

    def test_on_conflict_do_update_keeps_existing_values(self) -> None:
        self.assert_same(
            "INSERT INTO t (k, note) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET n = n + 5, note = excluded.note",
            ("alice", "revised"),
        )
        self.assertEqual(self.state()["alice"], ("1000", str(2 ** 70), "8", "revised"))

    def test_on_conflict_do_nothing(self) -> None:
        self.assert_same(
            "INSERT INTO t (k, stone) VALUES (?, xiuxian_int_store(?, 'stone', 'actor')) ON CONFLICT(k) DO NOTHING",
            ("alice", 5),
        )
        self.assertEqual(self.state()["alice"][0], "1000")

    # -- text and time ------------------------------------------------------

    def test_string_concatenation_and_quoted_identifiers(self) -> None:
        rows = self.assert_same("SELECT note || '-x' AS joined, \"k\" FROM t WHERE k = ?", ("alice",))
        self.assertEqual(rows, [["first-x", "alice"]])
        rows = self.assert_same("SELECT note || 'xiuxian_int_add(1,2)' AS joined FROM t WHERE k = ?", ("alice",), reset=False)
        self.assertEqual(rows, [["firstxiuxian_int_add(1,2)"]])

    def test_strftime_formats(self) -> None:
        for moment in ("2024-03-05 07:08:09", "2024-03-05T07:08:09.123456", "2024-03-05"):
            for fmt in ("%Y-%m-%d %H:%M:%S", "%H:%M", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S.%f", "%Y%m%d_%H%M%S",
                        "%Y%m%d%H%M%S", "%m-%d %H:%M", "%y%m%d", "%Y年%m月%d日 %H:%M:%S"):
                with self.subTest(moment=moment, fmt=fmt):
                    self.assert_same("SELECT strftime(?, ?) AS s", (fmt, moment))

    def test_strftime_epoch_seconds(self) -> None:
        # 2024-03-05 00:00:00 UTC is 1709596800; the zone of the MySQL session must not matter.
        rows = self.assert_same("SELECT strftime('%s', ?) AS s", ("2024-03-05 07:08:09",))
        self.assertEqual(rows, [["1709622489"]])
        rows = self.assert_same("SELECT strftime('%%', ?) AS s, strftime('%Y%%', ?) AS t", ("2024-03-05", "2024-03-05"), reset=False)
        self.assertEqual(rows, [["%", "2024%"]])

    def test_datetime_now_has_the_same_shape(self) -> None:
        self._on("sqlite")
        with DatabaseUnitOfWork(self.sqlite_db, read_only=True) as uow:
            shape = uow.query_one("SELECT length(datetime('now')) AS n, datetime('now') GLOB '[0-9][0-9][0-9][0-9]-*' AS ok")
        self._on("mysql")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            other = uow.query_one("SELECT length(datetime('now')) AS n, datetime('now') LIKE '%____-__-__ __:__:__' AS ok")
        self.assertEqual(shape, other)
        self.assertEqual(shape, {"n": 19, "ok": 1})

    def test_unsupported_statement_is_refused_loudly(self) -> None:
        _, mysql_outcome = self.run_both("INSERT INTO t (k) VALUES (?) RETURNING id", ("x",))
        self.assertEqual(mysql_outcome[0], "error")
        _, mysql_outcome = self.run_both("SELECT json_each(note) FROM t")
        self.assertEqual(mysql_outcome[0], "error")


class TypeofTests(_MySQLEnv):
    """``typeof()`` reports the storage type, which differs by design.

    SQLite keeps oversized exact integers as ASCII bytes in a TEXT column; on
    MySQL the same values are exact decimals, so they are integers.
    """

    def test_exact_decimals_are_integers_and_null_is_null(self) -> None:
        apply_ddl(self.db_a, MYSQL_DDL)
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k, stone) VALUES (?, xiuxian_int_store(?, 'stone', 'actor'))", ("alice", 2 ** 70))
            uow.execute("INSERT INTO t (k) VALUES (?)", ("bob",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT typeof(stone) AS kind FROM t WHERE k = ?", ("alice",))["kind"], "integer")
            self.assertEqual(uow.query_one("SELECT typeof(stone) AS kind FROM t WHERE k = ?", ("bob",))["kind"], "null")


if __name__ == "__main__":
    unittest.main()
