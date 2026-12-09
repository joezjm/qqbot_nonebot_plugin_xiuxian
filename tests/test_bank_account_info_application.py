from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.bank.account_info_application import BankAccountInfoApplication
class BankAccountInfoApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with mysql_client.connect(self.database) as connection:
            connection.execute("INSERT INTO user_xiuxian VALUES ('u1', 80)")
            connection.execute("INSERT INTO bank_accounts VALUES ('u1', 20, '1', 't')")
            pass
    def tearDown(self) -> None:
        self.temp.cleanup()
if __name__ == "__main__":
    unittest.main()