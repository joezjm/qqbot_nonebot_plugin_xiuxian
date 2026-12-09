from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.bank.transaction_service import BankDepositService
from tests.test_db_backend import db_backend
class BankDepositServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 1000))
        with db_backend.transaction(self.player_database) as conn:
            pass
            conn.execute("INSERT INTO bankinfo VALUES (%s, %s, %s, %s)", ("user", 200, "old", "1"))
        self.service = BankDepositService(self.game_database, self.player_database)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def state(self):
        with db_backend.connection(self.game_database) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player_database) as conn:
            row = conn.execute("SELECT savestone, savetime, banklevel FROM bankinfo WHERE user_id=%s", ("user",)).fetchone()
        return stone, (int(row[0]), str(row[1]), str(row[2]))
    def deposit(self, operation_id="deposit", amount=300, expected_saved=200, interest=20, settled_at="new"):
        return self.service.deposit(
            operation_id, "user", amount, expected_saved, "old", "1", interest, settled_at, 1000
        )
if __name__ == "__main__":
    unittest.main()