import re
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.economy_ledger.flow_expressions import flow_delta_expressions
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, mysql_functions
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_rewrite import rewrite_functions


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
