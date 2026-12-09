import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.beg.transaction_service import NoviceGiftClaimService
from nonebot_plugin_xiuxian_2.features.beg.migrations import apply_beg
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


class NoviceGiftClaimServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        self.created_at = datetime(2026, 7, 10, 8, 30)
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s)", ("u1", 10, self.created_at, 0))
            conn.execute("SELECT 1")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_platform_schema(uow)
            apply_beg(uow)
        self.service = NoviceGiftClaimService(self.database)
        self.rewards = [
            {"id": 101, "name": "青木剑", "type": "装备", "amount": 1},
            {"id": 102, "name": "引气诀", "type": "技能", "amount": 2},
        ]

    def tearDown(self):
        self.temp_dir.cleanup()

    def claim(self, operation_id="op-1", **overrides):
        arguments = {
            "operation_id": operation_id, "user_id": "u1",
            "expected_create_time": self.created_at,
            "claimed_at": self.created_at + timedelta(days=1),
            "max_age_days": 7, "stone": 500, "rewards": self.rewards,
            "max_goods_num": 1000,
        }
        arguments.update(overrides)
        return self.service.claim(**arguments)


    def assert_unchanged(self, expected_create_time=None):
        with db_backend.connection(self.database) as conn:
            user = conn.execute("SELECT stone,is_novice,create_time FROM user_xiuxian").fetchone()
            item_count = conn.execute("SELECT COUNT(*) FROM back").fetchone()[0]
        self.assertEqual(tuple(user[:2]), (10, 0))
        self.assertEqual(datetime.fromisoformat(str(user[2])), expected_create_time or self.created_at)
        self.assertEqual(item_count, 0)


if __name__ == "__main__":
    unittest.main()
