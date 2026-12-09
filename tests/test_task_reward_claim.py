from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from datetime import date
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.tasks.migrations import apply_task_claim, apply_task_progress
from nonebot_plugin_xiuxian_2.features.tasks.transaction_service import (
    TaskRewardClaimService,
)
from tests.test_db_backend import db_backend


class TaskRewardClaimTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game_database = root / "game.db"
        self.player_database = root / "player.db"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u')")
            conn.execute(
                "SELECT 1"


            )
        with db_backend.transaction(self.player_database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO xiuxian_tasks VALUES(%s,%s,%s,%s,%s,%s,%s)",
                (
                    "u",
                    "2026-07-14",
                    json.dumps({"d1": 1, "d2": 2}),
                    "[]",
                    "2026-W29",
                    json.dumps({"w1": 3}),
                    "[]",
                ),
            )
        with DatabaseUnitOfWork(self.game_database, immediate=True) as uow:
            apply_task_claim(uow)
        with DatabaseUnitOfWork(self.player_database, immediate=True) as uow:
            apply_task_progress(uow)
        self.service = TaskRewardClaimService(
            self.game_database, self.player_database
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    @staticmethod
    def tasks():
        return (
            {
                "key": "d1",
                "cycle": "daily",
                "name": "日常一",
                "target": 1,
                "rewards": {
                    "items": [
                        {"id": 10, "name": "奖励甲", "type": "道具", "amount": 1}
                    ]
                },
            },
            {
                "key": "d2",
                "cycle": "daily",
                "name": "日常二",
                "target": 2,
                "rewards": {
                    "items": [
                        {"id": 10, "name": "奖励甲", "type": "道具", "amount": 2}
                    ]
                },
            },
            {
                "key": "w1",
                "cycle": "weekly",
                "name": "周常一",
                "target": 3,
                "rewards": {
                    "items": [
                        {"id": 11, "name": "奖励乙", "type": "道具", "amount": 1}
                    ]
                },
            },
        )

    def claim(self, operation="claim", cycles=("daily", "weekly"), **changes):
        selected_tasks = tuple(
            task for task in self.tasks() if task["cycle"] in cycles
        )
        values = dict(
            operation_id=operation,
            user_id="u",
            cycles=cycles,
            periods={"daily": "2026-07-14", "weekly": "2026-W29"},
            tasks=selected_tasks,
            max_goods_num=10,
        )
        values.update(changes)
        return self.service.claim(**values)

    def quantity(self, item_id):
        with db_backend.connection(self.game_database) as conn:
            row = conn.execute(
                "SELECT goods_num FROM back WHERE user_id='u' AND goods_id=%s",
                (item_id,),
            ).fetchone()
            return int(row[0]) if row else 0

    def claimed(self, cycle):
        with db_backend.connection(self.player_database) as conn:
            return json.loads(
                conn.execute(
                    f"SELECT {cycle}_claimed FROM xiuxian_tasks WHERE user_id='u'"
                ).fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
