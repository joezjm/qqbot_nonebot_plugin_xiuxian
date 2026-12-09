import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.economy_ledger.flow_expressions import flow_delta_expressions
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class LedgerFlowExpressionsTests(unittest.TestCase):

    def test_missing_columns_and_fixed_whitelist(self):
        for asset in ("stone", "contribution"):
            for scope in ("base", "filtered"):
                self.assertEqual(set(flow_delta_expressions(set(), asset=asset, scope=scope).values()), {"0"})
        for asset, scope in (("stone; DROP", "base"), ("stone", "custom_alias")):
            with self.assertRaises(ValueError):
                flow_delta_expressions(set(), asset=asset, scope=scope)
