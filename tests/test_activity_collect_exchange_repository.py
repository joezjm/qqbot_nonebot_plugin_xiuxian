from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.application import ActivityApplication
from nonebot_plugin_xiuxian_2.features.activity.collect_exchange_repository import ActivityCollectExchangeSqlRepository
from nonebot_plugin_xiuxian_2.features.activity.migrations import apply_activity_state_legacy, apply_activity_state_schema
from nonebot_plugin_xiuxian_2.features.activity.repository import ActivityRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.features.activity import service


class ActivityCollectExchangeRepositoryTests(unittest.TestCase):
    rewards = (
        {"type": "stone", "quantity": 50, "name": "灵石", "desc": "获得 50 灵石"},
        {"id": 101, "type": "道具", "quantity": 2, "name": "福袋", "desc": "获得 福袋x2"},
    )

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            OperationLedger().ensure_schema(uow)
            uow.execute("INSERT INTO user_xiuxian VALUES('u',10)")
            uow.executemany(
                "INSERT INTO activity_collect_inventory(activity_key,user_id,word_char,count) "
                "VALUES('festival','u',?,?)",
                (("端", 2), ("午", 2), ("安", 1), ("康", 1)),
            )
        self.repository = ActivityCollectExchangeSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def exchange(self, operation_id: str = "exchange", **overrides):
        arguments = {
            "operation_id": operation_id,
            "user_id": "u",
            "activity_key": "festival",
            "phrase": "端午安康",
            "required_tokens": {"端": 1, "午": 1, "安": 1, "康": 1},
            "limit": 1,
            "rewards": self.rewards,
            "max_goods_num": 100,
        }
        arguments.update(overrides)
        return self.repository.exchange(**arguments)


if __name__ == "__main__":
    unittest.main()
