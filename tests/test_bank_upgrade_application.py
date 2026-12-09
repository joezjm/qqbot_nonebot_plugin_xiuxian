from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.bank.account_application import BankDepositApplication
from nonebot_plugin_xiuxian_2.features.bank.account_upgrade_application import BankUpgradeApplication
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.bank.upgrade_rules import decide_upgrade
class BankUpgradeTests(unittest.TestCase):
    def test_rule_rejects_insufficient_wallet(self) -> None:
        with self.assertRaisesRegex(ValueError, "stone_insufficient"):
            decide_upgrade(wallet=10, current_level="1", expected_level="1", next_level="2", cost=11)
if __name__ == "__main__":
    unittest.main()