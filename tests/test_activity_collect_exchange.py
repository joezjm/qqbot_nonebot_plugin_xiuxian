from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivityCollectExchangeService,
)
from tests.test_db_backend import db_backend


class ActivityCollectExchangeTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.activity_database = root / "activity.db"
        self.game_database = root / "game.db"
        with db_backend.transaction(self.activity_database) as conn:
            conn.executemany(
                "INSERT INTO activity_collect_inventory VALUES('festival','u',%s,%s,'')",
                (("端", 2), ("午", 2), ("安", 1), ("康", 1)),
            )
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',10)")
        self.service = ActivityCollectExchangeService(
            self.activity_database, self.game_database
        )
        self.tokens = {"端": 1, "午": 1, "安": 1, "康": 1}
        self.rewards = (
            {"type": "stone", "quantity": 50, "name": "灵石", "desc": "获得 50 灵石"},
            {"id": 101, "type": "道具", "quantity": 2, "name": "福袋", "desc": "获得 福袋x2"},
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def exchange(self, operation_id="exchange", *, service=None, **overrides):
        arguments = {
            "operation_id": operation_id,
            "user_id": "u",
            "activity_key": "festival",
            "phrase": "端午安康",
            "required_tokens": self.tokens,
            "limit": 1,
            "rewards": self.rewards,
            "max_goods_num": 100,
        }
        arguments.update(overrides)
        return (service or self.service).exchange(**arguments)


if __name__ == "__main__":
    unittest.main()
