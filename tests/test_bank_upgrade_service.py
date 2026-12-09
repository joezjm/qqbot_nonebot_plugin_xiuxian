from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.bank.transaction_service import BankUpgradeService
from tests.test_db_backend import db_backend
class BankUpgradeServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 1000))
        with db_backend.transaction(self.player_database) as conn:
            conn.execute("INSERT INTO bankinfo VALUES (%s, %s)", ("user", "1"))
        self.service = BankUpgradeService(self.game_database, self.player_database)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def state(self):
        with db_backend.connection(self.game_database) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player_database) as conn:
            level = str(conn.execute("SELECT banklevel FROM bankinfo WHERE user_id=%s", ("user",)).fetchone()[0])
        return stone, level
    def upgrade(self, operation_id="upgrade", expected="1", next_level="2", cost=300):
        return self.service.upgrade(operation_id, "user", expected, next_level, cost)
if __name__ == "__main__":
    unittest.main()