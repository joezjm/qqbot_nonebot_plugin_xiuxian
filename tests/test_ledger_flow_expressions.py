import os
import re
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.economy_ledger.flow_expressions import flow_delta_expressions
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, mysql_functions, mysql_uow
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite_functions
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import read_settings, schema_for


class LedgerFlowExpressionsTests(unittest.TestCase):

    def test_missing_columns_and_fixed_whitelist(self):
        for asset in ("stone", "contribution"):
            for scope in ("base", "filtered"):
                self.assertEqual(set(flow_delta_expressions(set(), asset=asset, scope=scope).values()), {"0"})
        for asset, scope in (("stone; DROP", "base"), ("stone", "custom_alias")):
            with self.assertRaises(ValueError):
                flow_delta_expressions(set(), asset=asset, scope=scope)

    def test_every_projection_has_a_mysql_counterpart(self):
        created = {re.match(r"CREATE FUNCTION (\w+)\(", sql).group(1) for sql in mysql_functions.statements()}
        columns = {"stone_delta", "sect_contribution_delta"}
        for asset in ("stone", "contribution"):
            for scope in ("base", "filtered"):
                for kind, expression in flow_delta_expressions(columns, asset=asset, scope=scope).items():
                    rewritten = rewrite_functions(f"SELECT {expression} FROM economy_ledger f")
                    called = set(re.findall(r"\b(xiuxian_\w+_\d+)\(", rewritten))
                    self.assertTrue(called <= created, (asset, scope, kind, called - created))
        stone_gross = rewrite_functions(f"SELECT {flow_delta_expressions(columns)['gross']}")
        self.assertIn("xiuxian_int_abs_3(\"stone_delta\",'stone_delta','ledger')", stone_gross)

    def test_mysql_strict_abs_carries_the_currency_context(self):
        abs_3 = next(sql for sql in mysql_functions.statements() if sql.startswith("CREATE FUNCTION xiuxian_int_abs_3("))
        self.assertIn("ctx_field VARCHAR(128), ctx_subject VARCHAR(128)", abs_3)
        self.assertIn(mysql_functions.CURRENCY_SIGNAL, abs_3)
        self.assertIn("DROP FUNCTION IF EXISTS xiuxian_int_abs_3", mysql_functions.drop_statements())


class MySqlFunctionRebuildTests(unittest.TestCase):
    """A version change rebuilds every function of a schema.

    ``xiuxian_typeof_1`` was missing from the drop list, so the v5 -> v6 rebuild
    dropped the other functions, stopped on ``1304 FUNCTION ... already exists``
    and left ``strftime_2`` (created after it) missing.
    """

    def test_drop_statements_cover_every_created_function(self):
        dropped = set(re.findall(r"DROP FUNCTION IF EXISTS (\w+)", "\n".join(mysql_functions.drop_statements())))
        created = {re.match(r"CREATE FUNCTION (\w+)\(", sql).group(1) for sql in mysql_functions.statements()}
        self.assertEqual(created - dropped, set())
        self.assertIn("typeof_1", dropped)

    def test_rebuild_replaces_a_stale_function_of_every_name(self):
        prefix = os.environ.get("XIUXIAN_MYSQL_SCHEMA_PREFIX", "")
        if not prefix or not os.environ.get("XIUXIAN_MYSQL_USER"):
            self.skipTest("needs the isolated test schemas (XIUXIAN_MYSQL_SCHEMA_PREFIX)")
        schema, _ = schema_for("xiuxian.db")
        # The guard of the shared fixture: DDL only ever reaches a prefixed schema.
        self.assertTrue(schema.startswith(prefix), schema)
        import mysql.connector

        options = {
            key: value
            for key, value in read_settings().items()
            if value is not None and key not in ("get_timeout", "autocommit")
        }
        cnx = mysql.connector.connect(**options, autocommit=True)
        self.addCleanup(cnx.close)
        cur = cnx.cursor()
        # install_functions returns before its USE when the schema is current.
        cur.execute(f"USE `{schema}`")
        mysql_uow.install_functions(cnx, schema)

        stale = next(sql for sql in mysql_functions.statements() if sql.startswith("CREATE FUNCTION xiuxian_typeof_1("))
        cur.execute("DROP FUNCTION xiuxian_typeof_1")
        cur.execute(stale.replace(mysql_functions.VERSION_COMMENT, "xiuxian-functions:v0"))
        wanted = len(mysql_functions.statements())
        self.assertEqual(mysql_uow._current_version_count(cur, schema), (wanted - 1, wanted))

        mysql_uow.install_functions(cnx, schema)

        self.assertEqual(mysql_uow._current_version_count(cur, schema), (wanted, wanted))
