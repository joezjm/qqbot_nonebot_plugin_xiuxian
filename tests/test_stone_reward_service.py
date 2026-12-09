from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.back.transaction_service import (
    StoneItemRewardService,
)
from tests.test_db_backend import db_backend


class StoneItemRewardServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "xiuxian.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user-1", 100))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s)", ("user-1", 20020, 3, 3))
        self.service = StoneItemRewardService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql: str):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql).fetchone()[0]

    def apply(self, operation_id="stone-bag-1", rewards=(10, 20)):
        return self.service.apply(
            operation_id,
            "user-1",
            reward_type="spirit_stone_bag",
            item_id=20020,
            rewards=rewards,
        )


if __name__ == "__main__":
    unittest.main()
