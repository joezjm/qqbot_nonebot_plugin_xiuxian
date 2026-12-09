import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_dungeon_reward import (
    DungeonRewardResult,
    DungeonRewardService,
)
from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import (
    DungeonRewardResult as ShimDungeonRewardResult,
    DungeonRewardService as ShimDungeonRewardService,
)
from tests.test_db_backend import db_backend


class DungeonRewardServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.executemany("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", [("a", 1, 10), ("b", 2, 20)])
            conn.execute("SELECT 1")
        self.service = DungeonRewardService(self.database)
        self.rewards = [{"user_id": "a", "stone": 3, "exp": 4, "items": [{"id": 1, "name": "item", "type": "type", "amount": 1}]}, {"user_id": "b", "stone": 5, "exp": 6, "items": []}]

    def tearDown(self):
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            users = conn.execute("SELECT user_id,stone,exp FROM user_xiuxian ORDER BY user_id").fetchall()
            item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("a", 1)).fetchone()
        return [tuple(row) for row in users], tuple(map(int, item)) if item else None


