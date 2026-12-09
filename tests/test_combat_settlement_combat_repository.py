from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.combat_settlement.repository import CombatSettlementSqlRepository


class Clock:
    def now(self):
        return datetime(2026, 9, 14, 10)


class CombatRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with mysql_client.connect(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES ('u', 10)")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
        with mysql_client.connect(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_daily_limit VALUES ('u', '2026-09-14', 0, 0)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO map_combat_settlement VALUES ('u', 'snap')")
        self.repo = CombatSettlementSqlRepository(self.game, self.player, clock=Clock())

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, op="op", snapshot="snap", max_goods_num=10):
        return self.repo.settle(op, "u", {"date": "2026-09-14", "combat_count": "0", "resource_total_count": "0"}, snapshot, 4, 5, ({"id": 1, "name": "材料", "type": "材料", "amount": 2},), max_goods_num)


if __name__ == "__main__":
    unittest.main()
