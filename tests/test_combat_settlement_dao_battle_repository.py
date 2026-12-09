import json
from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.combat_settlement.repository import DaoBattleSqlRepository


class DaoBattleRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.player, self.game = root / "player.db", root / "game.db"
        with mysql_client.connect(self.game) as conn:
            conn.execute("DELETE FROM user_xiuxian WHERE user_id='b'")
            conn.executemany("INSERT INTO user_xiuxian VALUES (?)", [("a",), ("b",)])
        with mysql_client.connect(self.player) as conn:
            conn.execute("DELETE FROM user_xiuxian WHERE user_id='b'")
            conn.executemany("INSERT INTO map_status VALUES (?,?,?,?)", [("a", "凡界", "一重天", "n1"), ("b", "凡界", "一重天", "n1")])
            conn.execute("DELETE FROM user_xiuxian WHERE user_id='b'")
            conn.execute("DELETE FROM user_xiuxian WHERE user_id='b'")
        self.repo = DaoBattleSqlRepository(self.player, self.game)

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
