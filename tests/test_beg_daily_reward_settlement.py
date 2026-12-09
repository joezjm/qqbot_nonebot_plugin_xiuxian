import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.beg.transaction_service import BegDailyRewardService
from nonebot_plugin_xiuxian_2.features.beg.migrations import apply_beg
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend
class BegDailyRewardServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        self.created_at = datetime(2026, 7, 10, 8, 30)
        with db_backend.transaction(self.database) as conn:
            pass
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s,%s,%s,%s)",
                ("u1", 100, self.created_at, 0, None, "天灵根", "练气境初期"),
            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_beg(uow)
        self.service = BegDailyRewardService(self.database)
    def tearDown(self):
        self.temp_dir.cleanup()
    def settle(self, operation_id="beg-op", **overrides):
        arguments = {
            "operation_id": operation_id,
            "user_id": "u1",
            "expected_create_time": self.created_at,
            "expected_stone": 100,
            "expected_sect_id": None,
            "expected_root_type": "天灵根",
            "expected_level": "练气境初期",
            "settled_at": self.created_at + timedelta(days=1),
            "max_age_days": 7,
            "eligible_levels": ("练气境初期", "练气境中期"),
            "stone_reward": 456,
        }
        arguments.update(overrides)
        return self.service.settle(**arguments)
    def assert_unchanged(self, stone, is_beg):
        with db_backend.connection(self.database) as conn:
            actual = tuple(conn.execute("SELECT stone,is_beg FROM user_xiuxian").fetchone())
            count = (
                conn.execute("SELECT COUNT(*) FROM beg_daily_reward_operations").fetchone()[0]
                if conn.table_exists("beg_daily_reward_operations")
                else 0
            )
        self.assertEqual((stone, is_beg), actual)
        self.assertEqual(0, count)
if __name__ == "__main__":
    unittest.main()