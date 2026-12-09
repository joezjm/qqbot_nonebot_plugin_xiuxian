import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.rift.transaction_service import RiftDemonTokenBattleSettlementService
from tests.test_db_backend import db_backend


class RiftDemonTokenBattleSettlementTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        self.rift = {"name": "boss", "rank": 4}
        with db_backend.transaction(self.game_db) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1000,500,100,80)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'now','30')")
            conn.execute("INSERT INTO rift_entries VALUES('u',%s,'active')", (json.dumps(self.rift),))
            conn.execute("INSERT INTO back VALUES('u',20018,'token','item',1,'','',1)")
        with db_backend.transaction(self.player_db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO rift VALUES('u',3)")
        self.service = RiftDemonTokenBattleSettlementService(self.game_db, self.player_db)
        self.user = {"stone": 1000, "exp": 500, "hp": 100, "mp": 80}
        self.win = {"delta": {"stone": 250, "exp": 75, "hp": -30, "mp": -20}, "statistics": {"rift_combat": 1}, "message": "fixed win"}

    def tearDown(self):
        self.temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
