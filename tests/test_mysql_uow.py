"""MySQL implementation of DatabaseUnitOfWork, run against a throwaway server.

The suite is skipped unless ``XIUXIAN_TEST_MYSQL_SOCKET`` (or
``XIUXIAN_TEST_MYSQL_HOST``) points at an instance that may be written to.
Every test uses its own ``t_<name>`` schema, created and dropped by the test.

    XIUXIAN_TEST_MYSQL_SOCKET=/tmp/xiuxian-mysql80/mysql.sock \
    XIUXIAN_TEST_MYSQL_USER=root python -m pytest tests/test_mysql_uow.py
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import MySQLNotConfigured
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import (
    MySQLOperationalError,
    MySQLUnitOfWork,
    apply_ddl,
    close_pool,
)

# Table used by the unit-of-work tests (valid MySQL DDL).
TEST_TABLE = (
    "CREATE TABLE IF NOT EXISTS t ("
    "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, "
    "k VARCHAR(64) NOT NULL, "
    "n DECIMAL(65,0) NOT NULL DEFAULT 0, "
    "UNIQUE KEY uk_k (k))"
)
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import (
    DatabaseUnitOfWork,
    is_database_busy,
)

SOCKET = os.environ.get("XIUXIAN_TEST_MYSQL_SOCKET", "")
HOST = os.environ.get("XIUXIAN_TEST_MYSQL_HOST", "")
USER = os.environ.get("XIUXIAN_TEST_MYSQL_USER", "root")
SUPPORTED = bool(SOCKET or HOST)


def _drop_schemas(prefix: str) -> None:
    import mysql.connector

    options = {"unix_socket": SOCKET} if SOCKET else {"host": HOST}
    cnx = mysql.connector.connect(user=USER, **options)
    cur = cnx.cursor()
    cur.execute("SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME LIKE %s", (f"{prefix}%",))
    for (name,) in cur.fetchall():
        cur.execute(f"DROP DATABASE `{name}`")
    cnx.close()


class _MySQLEnv(unittest.TestCase):
    """Shared set-up: MySQL environment, two throwaway schemas, clean-up.

    Not collected on its own (no ``test`` methods). Subclasses decide whether
    to skip when no server is configured.
    """

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.db_a = root / "muow_a.db"
        self.db_b = root / "muow_b.db"
        self.schema_a, self.schema_b = "t_muow_a", "t_muow_b"
        _drop_schemas("t_muow")
        env = {
            "XIUXIAN_DB_BACKEND": "mysql",
            "XIUXIAN_MYSQL_USER": USER,
        }
        if SOCKET:
            env["XIUXIAN_MYSQL_SOCKET"] = SOCKET
        else:
            env["XIUXIAN_MYSQL_HOST"] = HOST
        self._saved = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        close_pool()
        db_backend.set_dialect("mysql")

    def tearDown(self) -> None:
        close_pool()
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        db_backend.set_dialect("sqlite")
        try:
            _drop_schemas("t_muow")
        finally:
            self.directory.cleanup()

    def _create(self, database=None) -> None:
        # Schema is created outside any transaction: a unit of work refuses DDL.
        apply_ddl(database or self.db_a, [TEST_TABLE])


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLUnitOfWorkTests(_MySQLEnv):

    # -- construction ------------------------------------------------------

    def test_mysql_backend_yields_the_mysql_unit_of_work(self) -> None:
        self.assertEqual(db_backend.get_database_backend(), "mysql")
        uow = DatabaseUnitOfWork(self.db_a)
        self.assertIsInstance(uow, MySQLUnitOfWork)
        self.assertEqual(uow.schema, self.schema_a)

    def test_dispatch_honours_the_environment_not_a_typo(self) -> None:
        os.environ["XIUXIAN_DB_BACKEND"] = "postgres"
        with self.assertRaises(ValueError):
            db_backend.get_database_backend()

    # -- reads and writes ---------------------------------------------------

    def test_rows_are_indexable_and_dict_able(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("first", 2 ** 63 + 5))
        with DatabaseUnitOfWork(self.db_a) as uow:
            row = uow.query_one("SELECT id, k, n FROM t WHERE k = ?", ("first",))
            self.assertEqual(row["k"], "first")
            self.assertEqual(int(row["n"]), 2 ** 63 + 5)
            self.assertEqual(dict(row)["k"], "first")
            raw = uow.execute("SELECT id, k, n FROM t WHERE k = ?", ("first",)).fetchone()
            self.assertEqual(raw[1], "first")
            self.assertEqual(raw[0], 1)
            self.assertIsNone(uow.query_one("SELECT id FROM t WHERE k = ?", ("absent",)))
            self.assertEqual(len(uow.query_all("SELECT id FROM t")), 1)

    def test_question_marks_and_literal_percent_coexist(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("a%b",))
            uow.execute("INSERT INTO t (k) VALUES (?)", ("zzz",))
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t WHERE k LIKE ?", ("%a%",))["c"], 1)
            self.assertEqual(uow.query_one("SELECT 'a%' AS l, ? AS p", ("x",))["l"], "a%")

    def test_cursor_exposes_rowcount_and_lastrowid(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            cursor = uow.execute("INSERT INTO t (k) VALUES (?)", ("one",))
            self.assertEqual(cursor.rowcount, 1)
            self.assertEqual(cursor.lastrowid, 1)
            self.assertEqual(uow.execute("INSERT IGNORE INTO t (k) VALUES (?)", ("one",)).rowcount, 0)

    def test_executemany(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.executemany("INSERT INTO t (k) VALUES (?)", [("a",), ("b",), ("c",)])
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 3)

    # -- transaction semantics ---------------------------------------------

    def test_exit_without_exception_commits(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("kept",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNotNone(uow.query_one("SELECT 1 FROM t WHERE k = ?", ("kept",)))

    def test_exit_with_exception_rolls_back(self) -> None:
        self._create()
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("gone",))
                raise RuntimeError("boom")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_early_commit_survives_a_later_exception(self) -> None:
        self._create()
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("committed",))
                uow.commit()
                uow.execute("INSERT INTO t (k) VALUES (?)", ("rolled_back",))
                raise RuntimeError("after commit")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual([r["k"] for r in uow.query_all("SELECT k FROM t ORDER BY k")], ["committed"])

    def test_connection_rollback_discards_pending_writes(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("pending",))
            uow.connection.rollback()
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_savepoint_rolls_back_only_the_nested_part(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("outer",))
            with self.assertRaises(ValueError):
                with uow.savepoint("inner"):
                    uow.execute("INSERT INTO t (k) VALUES (?)", ("inner",))
                    raise ValueError("discard me")
            uow.execute("INSERT INTO t (k) VALUES (?)", ("after",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual([r["k"] for r in uow.query_all("SELECT k FROM t ORDER BY k")], ["after", "outer"])

    def test_read_only_rejects_writes(self) -> None:
        self._create()
        with self.assertRaises(Exception):
            with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("nope",))
        # Nothing was written, and the pool hands out a healthy connection next.
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_read_only_on_missing_schema_reports_missing_database(self) -> None:
        with self.assertRaises(FileNotFoundError):
            with DatabaseUnitOfWork(self.directory.name + "/muow_missing.db", read_only=True):
                pass

    # -- values ------------------------------------------------------------

    def test_int_wider_than_int64_round_trips_exactly(self) -> None:
        self._create()
        value = 10 ** 40 + 7
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("wide", value))
            uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("edge", 2 ** 64))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(int(uow.query_one("SELECT n FROM t WHERE k = ?", ("wide",))["n"]), value)
            self.assertEqual(int(uow.query_one("SELECT n FROM t WHERE k = ?", ("edge",))["n"]), 2 ** 64)

    def test_value_beyond_decimal_range_is_refused_before_the_server(self) -> None:
        self._create()
        with self.assertRaises(ValueError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("huge", 10 ** 66))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    # -- locking -----------------------------------------------------------

    def test_immediate_serializes_writers_and_releases_on_exit(self) -> None:
        self._create()
        entered = threading.Event()
        release = threading.Event()

        def holder():
            with DatabaseUnitOfWork(self.db_a, immediate=True) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("holder",))
                entered.set()
                release.wait(10)

        thread = threading.Thread(target=holder)
        thread.start()
        self.assertTrue(entered.wait(10))
        try:
            started = time.monotonic()
            with self.assertRaises(MySQLOperationalError) as caught:
                with DatabaseUnitOfWork(self.db_a, immediate=True, timeout=1):
                    pass
            self.assertTrue(is_database_busy(caught.exception))
            self.assertGreaterEqual(time.monotonic() - started, 0.9)
        finally:
            release.set()
            thread.join(10)
        # The lock went away with the first transaction, and the row was committed.
        started = time.monotonic()
        with DatabaseUnitOfWork(self.db_a, immediate=True, timeout=1) as uow:
            self.assertEqual(uow.query_one("SELECT k FROM t")["k"], "holder")
        self.assertLess(time.monotonic() - started, 0.9)

    def test_lock_survives_early_commit_until_exit(self) -> None:
        self._create()
        entered = threading.Event()
        release = threading.Event()

        def holder():
            with DatabaseUnitOfWork(self.db_a, immediate=True) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("first",))
                uow.commit()
                entered.set()
                release.wait(10)

        thread = threading.Thread(target=holder)
        thread.start()
        self.assertTrue(entered.wait(10))
        try:
            with self.assertRaises(MySQLOperationalError):
                with DatabaseUnitOfWork(self.db_a, immediate=True, timeout=1):
                    pass
        finally:
            release.set()
            thread.join(10)

    # -- attached schemas --------------------------------------------------

    def test_attached_schema_rolls_back_together(self) -> None:
        self._create()
        self._create(self.db_b)
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.attach_database(self.db_b, "other")
                uow.execute("INSERT INTO t (k) VALUES (?)", ("a-row",))
                uow.execute("INSERT INTO other.t (k) VALUES (?)", ("b-row",))
                raise RuntimeError("abort both")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)
        with DatabaseUnitOfWork(self.db_b, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_attached_schema_commits_together(self) -> None:
        self._create()
        self._create(self.db_b)
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.attach_database(self.db_b, "other")
            uow.execute("INSERT INTO t (k) VALUES (?)", ("a-row",))
            uow.execute("INSERT INTO other.t (k) VALUES (?)", ("b-row",))
        with DatabaseUnitOfWork(self.db_b, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT k FROM t")["k"], "b-row")

    def test_attach_statement_form_and_alias_rewrite(self) -> None:
        self._create()
        self._create(self.db_b)
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute('ATTACH DATABASE ? AS "muow_b"', (str(self.db_b),))
            uow.execute("INSERT INTO muow_b.t (k) VALUES (?)", ("via_alias",))
        with DatabaseUnitOfWork(self.db_b, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT k FROM t")["k"], "via_alias")

    # -- SQLite-only statements --------------------------------------------

    def test_an_unsupported_pragma_is_rejected_loudly(self) -> None:
        self._create()
        with self.assertRaises(NotImplementedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("PRAGMA integrity_check")

    def test_unconfigured_endpoint_is_reported(self) -> None:
        os.environ.pop("XIUXIAN_MYSQL_SOCKET", None)
        os.environ.pop("XIUXIAN_MYSQL_HOST", None)
        os.environ["XIUXIAN_MYSQL_USER"] = ""
        with self.assertRaises(MySQLNotConfigured):
            with DatabaseUnitOfWork(self.db_a):
                pass


class SqlitePathUnchangedTests(unittest.TestCase):
    """The default (SQLite) backend must behave exactly as before."""

    def setUp(self) -> None:
        self._saved = os.environ.pop("XIUXIAN_DB_BACKEND", None)
        db_backend.set_dialect("sqlite")

    def tearDown(self) -> None:
        if self._saved is not None:
            os.environ["XIUXIAN_DB_BACKEND"] = self._saved
        db_backend.set_dialect("sqlite")

    def test_sqlite_backend_still_yields_the_sqlite_unit_of_work(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "sqlite_keep.db")
            self.assertEqual(db_backend.get_database_backend(), "sqlite")
            uow = DatabaseUnitOfWork(database)
            self.assertNotIsInstance(uow, MySQLUnitOfWork)
            self.assertIs(type(uow), DatabaseUnitOfWork)
            with uow as unit:
                unit.execute("CREATE TABLE t (k TEXT PRIMARY KEY)")
                unit.execute("INSERT INTO t VALUES (?)", ("kept",))
            connection = sqlite3.connect(database)
            self.assertEqual(connection.execute("SELECT k FROM t").fetchall(), [("kept",)])
            connection.close()


if __name__ == "__main__":
    unittest.main()
