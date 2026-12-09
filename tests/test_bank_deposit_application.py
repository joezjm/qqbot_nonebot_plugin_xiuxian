from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.bank.account_application import BankDepositApplication
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
class BankDepositApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with mysql_client.connect(self.database) as connection:
            connection.execute("INSERT INTO user_xiuxian VALUES ('u1', 1000)")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_bank_accounts(uow)
        self.application = BankDepositApplication(self.database)
    def tearDown(self) -> None:
        self.temp.cleanup()
if __name__ == "__main__":
    unittest.main()