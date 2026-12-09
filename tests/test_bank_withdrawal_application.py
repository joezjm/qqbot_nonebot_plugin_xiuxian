from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.bank.account_application import BankDepositApplication
from nonebot_plugin_xiuxian_2.features.bank.account_withdrawal_application import BankWithdrawalApplication
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.bank.withdrawal_rules import decide_withdraw
class BankWithdrawalTests(unittest.TestCase):
    def test_rule_rejects_insufficient_saved(self) -> None:
        with self.assertRaisesRegex(ValueError, "saved_stone_insufficient"):
            decide_withdraw(wallet=0, saved=10, amount=11, interest=0)
if __name__ == "__main__":
    unittest.main()