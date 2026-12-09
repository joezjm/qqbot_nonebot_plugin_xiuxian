from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.back.migrations import apply_stone_reward
from nonebot_plugin_xiuxian_2.features.back.stone_reward_application import StoneRewardApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class StoneRewardApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "stone-reward.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("user", 100))
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s)", ("user", 20020, 3, 3))
        with DatabaseUnitOfWork(self.database) as uow:
            apply_stone_reward(uow)
        self.application = StoneRewardApplication(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql: str, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()[0]


if __name__ == "__main__":
    unittest.main()
