"""SQLite-statement compatibility of MySQLUnitOfWork (step 2).

Run together with tests/test_mysql_uow.py; same opt-in through
``XIUXIAN_TEST_MYSQL_SOCKET`` / ``XIUXIAN_TEST_MYSQL_HOST``.

The rule these tests protect: a statement MySQL would treat as DDL is never
executed while the transaction already did work (MySQL commits implicitly on
DDL), so the existing "ensure table / ensure column" code on request paths
keeps its SQLite behaviour on MySQL.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from tests.test_mysql_uow import SUPPORTED, _MySQLEnv

from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import DDLNotAllowedError, apply_ddl
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork

TABLE = (
    "CREATE TABLE t ("
    "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, "
    "k VARCHAR(64) NOT NULL DEFAULT 'x', "
    "n DECIMAL(65,0), "
    "UNIQUE KEY uk_k (k))"
)
LEGACY_DDL = "CREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT DEFAULT 'x', n NUMERIC)"


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class SQLiteStatementCompatibilityTests(_MySQLEnv):
    """Reuses the environment set-up of the unit-of-work tests."""

    def setUp(self) -> None:
        super().setUp()
        apply_ddl(self.db_a, [TABLE])
        apply_ddl(self.db_b, [TABLE])
        with DatabaseUnitOfWork(self.db_b) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("b-row",))

    # -- PRAGMA table_info -------------------------------------------------

    def test_pragma_table_info_has_the_sqlite_row_shape(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            rows = uow.query_all(f'PRAGMA "{self.schema_a}".table_info("t")')
        self.assertEqual(
            [(r["cid"], r["name"], r["type"], r["notnull"], r["pk"]) for r in rows],
            [(0, "id", "BIGINT", 1, 1), (1, "k", "VARCHAR", 1, 0), (2, "n", "DECIMAL", 0, 0)],
        )
        self.assertEqual(str(rows[1]["dflt_value"]).strip("'"), "x")
        self.assertIsNone(rows[2]["dflt_value"])

    def test_pragma_table_info_is_usable_through_execute(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            rows = uow.execute("PRAGMA table_info(t)").fetchall()
            self.assertEqual([row["name"] for row in rows], ["id", "k", "n"])

    def test_pragma_table_xinfo_adds_the_hidden_column(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            rows = uow.query_all("PRAGMA table_xinfo(t)")
        self.assertEqual([r["hidden"] for r in rows], [0, 0, 0])

    def test_pragma_table_info_on_an_attached_alias(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            uow.attach_database(self.db_b, "other")
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM other.t")["c"], 1)
            self.assertEqual(uow.query_one('PRAGMA "other".table_info("t")')["name"], "id")
            # A qualifier that is neither an ATTACH alias nor a schema is unknown.
            self.assertEqual(uow.query_all('PRAGMA "not_attached".table_info(t)'), [])

    def test_pragma_table_info_of_a_missing_table_is_empty(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_all("PRAGMA table_info(nope)"), [])

    # -- other pragmas -----------------------------------------------------

    def test_setting_pragmas_are_accepted_and_do_nothing(self) -> None:
        with DatabaseUnitOfWork(self.db_a) as uow:
            for statement in ("PRAGMA foreign_keys=ON", "PRAGMA busy_timeout=5000", "PRAGMA journal_mode=WAL"):
                uow.execute(statement)
            uow.execute("INSERT INTO t (k) VALUES (?)", ("after-pragmas",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNotNone(uow.query_one("SELECT 1 x FROM t WHERE k = ?", ("after-pragmas",)))

    def test_an_unknown_pragma_is_rejected_loudly(self) -> None:
        with self.assertRaises(NotImplementedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("PRAGMA quick_check")

    # -- sqlite_master -----------------------------------------------------

    def test_sqlite_master_lookup_lists_tables(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNotNone(uow.query_one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", ("t",)))
            self.assertIsNone(uow.query_one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", ("absent",)))
            # the explicit unique index and the implicit PRIMARY index, as SQLite lists them
            self.assertEqual(
                {r["name"] for r in uow.query_all("SELECT name FROM sqlite_master WHERE type='index'")},
                {"uk_k", "PRIMARY"},
            )
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM main.sqlite_master WHERE type='table'")["c"], 1)

    def test_sqlite_master_on_an_attached_alias_and_main(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            uow.attach_database(self.db_b, "other")
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM other.sqlite_master WHERE type='table'")["c"], 1)
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM main.sqlite_master WHERE type='table'")["c"], 1)

    def test_sqlite_master_inside_a_string_literal_is_not_rewritten(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT 'sqlite_master' AS v")["v"], "sqlite_master")

    def test_sqlite_master_reports_sql_as_null(self) -> None:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNone(uow.query_one("SELECT sql FROM sqlite_master WHERE name = ?", ("t",))["sql"])

    # -- CREATE TABLE ------------------------------------------------------

    def test_create_table_if_not_exists_on_an_existing_table_does_not_commit(self) -> None:
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("pending",))
                uow.execute(LEGACY_DDL)  # must become a no-op
                raise RuntimeError("force rollback")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)
        # and the table is untouched: no SQLite DDL was ever run against it
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            row = uow.query_one(
                "SELECT DATA_TYPE AS type FROM information_schema.columns "
                "WHERE table_schema = ? AND table_name = 't' AND column_name = 'id'",
                (self.schema_a,),
            )
            self.assertEqual(row["type"], "bigint")

    def test_create_table_when_missing_is_refused_with_a_clear_error(self) -> None:
        with self.assertRaises(DDLNotAllowedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("CREATE TABLE IF NOT EXISTS fresh (id INTEGER PRIMARY KEY, k TEXT)")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNone(uow.query_one("SELECT name FROM sqlite_master WHERE name = ?", ("fresh",)))

    def test_create_table_with_alias_qualifier_resolves_the_schema(self) -> None:
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.attach_database(self.db_b, "other")
            uow.execute("INSERT INTO t (k) VALUES (?)", ("a-pending",))
            uow.execute("CREATE TABLE IF NOT EXISTS other.t (id INTEGER PRIMARY KEY)")  # exists -> no-op
            uow.commit()
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNotNone(uow.query_one("SELECT 1 x FROM t WHERE k = ?", ("a-pending",)))

    # -- indexes and columns -----------------------------------------------

    def test_create_index_if_not_exists_on_an_existing_index_is_a_noop(self) -> None:
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("pending",))
                uow.execute("CREATE UNIQUE INDEX IF NOT EXISTS uk_k ON t (k)")
                raise RuntimeError("force rollback")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_create_index_when_missing_is_refused(self) -> None:
        with self.assertRaises(DDLNotAllowedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("CREATE INDEX IF NOT EXISTS idx_n ON t (n)")

    def test_alter_table_add_an_existing_column_is_a_noop(self) -> None:
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("pending",))
                uow.execute("ALTER TABLE t ADD COLUMN k VARCHAR(64) NOT NULL DEFAULT 'x'")
                uow.execute(f'ALTER TABLE "{self.schema_a}"."t" ADD COLUMN "n" DECIMAL(65,0)')
                raise RuntimeError("force rollback")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_alter_table_add_a_missing_column_is_refused(self) -> None:
        with self.assertRaises(DDLNotAllowedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("ALTER TABLE t ADD COLUMN extra TEXT")

    def test_drop_table_is_refused_inside_a_unit_of_work(self) -> None:
        with self.assertRaises(DDLNotAllowedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("DROP TABLE t")

    # -- the common "ensure column then write" sequence ----------------------

    def test_ensure_column_then_write_keeps_one_transaction(self) -> None:
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute(LEGACY_DDL)
            columns = {row["name"] for row in uow.query_all("PRAGMA table_info(t)")}
            if "k" not in columns:  # the branch every "ensure column" helper has
                uow.execute("ALTER TABLE t ADD COLUMN k VARCHAR(64) NOT NULL DEFAULT 'x'")
            uow.execute("INSERT INTO t (k) VALUES (?)", ("ensured",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNotNone(uow.query_one("SELECT 1 x FROM t WHERE k = ?", ("ensured",)))


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class CatalogSchemaTests(unittest.TestCase):
    """The five catalogued database files map to the real schemas."""

    def test_catalogued_files_map_to_their_schemas(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import schema_for

        self.assertEqual(schema_for("/data/xiuxian.db"), ("game_data", True))
        self.assertEqual(schema_for("/data/player.db"), ("player_data", True))
        self.assertEqual(schema_for("/data/trade.db"), ("trade_data", True))
        self.assertEqual(schema_for("/data/xiuxian_impart.db"), ("impart_data", True))
        self.assertEqual(schema_for("/data/message.db"), ("message_data", True))
        self.assertEqual(schema_for("/tmp/pytest-0/sign in.db"), ("t_sign_in", False))


if __name__ == "__main__":
    unittest.main()
