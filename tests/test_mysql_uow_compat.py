"""legacy engine-statement compatibility of MySQLUnitOfWork (step 2).

Run together with tests/test_mysql_uow.py; same opt-in through
``XIUXIAN_TEST_MYSQL_SOCKET`` / ``XIUXIAN_TEST_MYSQL_HOST``.

The rule these tests protect: a statement MySQL would treat as DDL is never
executed while the transaction already did work (MySQL commits implicitly on
DDL), so the existing "ensure table / ensure column" code on request paths
keeps its legacy engine behaviour on MySQL.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from tests.test_mysql_uow import SUPPORTED, _MySQLEnv

from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import DDLNotAllowedError
from tests import mysql_client
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import DatabaseUnitOfWork

TABLE = (
    "CREATE TABLE t ("
    "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, "
    "k VARCHAR(64) NOT NULL DEFAULT 'x', "
    "n DECIMAL(65,0), "
    "UNIQUE KEY uk_k (k))"
)
LEGACY_DDL = "CREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT DEFAULT 'x', n NUMERIC)"


class StatementShapeTests(unittest.TestCase):
    """Recognition helpers; pure text, no MySQL needed."""

    def test_index_expression_detection(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_compat as compat

        expression = (
            'CREATE INDEX IF NOT EXISTS "arena_score_exact_order_v1" ON "arena" '
            "(CASE WHEN score IS NULL THEN 0 ELSE 1 END, CAST(score AS INTEGER) DESC, user_id)"
        )
        self.assertTrue(compat.index_is_expression_only(expression))
        self.assertTrue(compat.index_is_expression_only("CREATE INDEX i ON t (xiuxian_int_sort_key(n))"))
        for plain in (
            "CREATE INDEX i ON t (a, b DESC)",
            'CREATE INDEX i ON t ("a" COLLATE NOCASE, `b`)',
            "CREATE INDEX i ON main.t (a ASC)",
            "CREATE UNIQUE INDEX u ON t (CAST(a AS INTEGER))",  # a rule, never skipped
            "SELECT 1",
        ):
            self.assertFalse(compat.index_is_expression_only(plain), plain)


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class SQLiteStatementCompatibilityTests(_MySQLEnv):
    """Reuses the environment set-up of the unit-of-work tests."""

    def setUp(self) -> None:
        super().setUp()
        mysql_client.require_tables(self.db_a, [TABLE])
        mysql_client.require_tables(self.db_b, [TABLE])
        with DatabaseUnitOfWork(self.db_b) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("b-row",))

    # -- PRAGMA table_info -------------------------------------------------


    # -- other pragmas -----------------------------------------------------


    # -- sqlite_master -----------------------------------------------------


    # -- CREATE TABLE ------------------------------------------------------


    # -- indexes and columns -----------------------------------------------


    # -- the common "ensure column then write" sequence ----------------------


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class CatalogSchemaTests(unittest.TestCase):
    """The five catalogued database files map to the real schemas."""


if __name__ == "__main__":
    unittest.main()
