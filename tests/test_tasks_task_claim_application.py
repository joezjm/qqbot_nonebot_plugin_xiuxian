from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, ReconcileService
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.tasks.application import TaskClaimApplication
from nonebot_plugin_xiuxian_2.features.tasks.migrations import (
    apply_task_claim,
    apply_task_claim_player,
    apply_task_claim_recovery,
    apply_task_progress,
)


class TaskClaimApplicationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with mysql_client.connect(self.game) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("DROP TRIGGER fail_claim_confirmation")
            conn.execute("INSERT INTO user_xiuxian VALUES('u')")
            conn.execute(
                "SELECT 1"


            )
        with mysql_client.connect(self.player) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO xiuxian_tasks VALUES(?,?,?,?,?,?,?)",
                (
                    "u",
                    "2026-09-27",
                    json.dumps({"d1": 1, "d2": 2}),
                    "[]",
                    "2026-W39",
                    json.dumps({"w1": 3}),
                    "[]",
                ),
            )
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            apply_platform_schema(uow)
            apply_task_claim(uow)
            apply_task_claim_recovery(uow)
        with DatabaseUnitOfWork(self.player, immediate=True) as uow:
            apply_task_progress(uow)
            apply_task_claim_player(uow)
        self.app = TaskClaimApplication(self.game, self.player)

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
                "rewards": {"items": [{"id": 10, "name": "奖励甲", "type": "道具", "amount": 1}]},
            },
            {
                "key": "d2",
                "cycle": "daily",
                "name": "日常二",
                "target": 2,
                "rewards": {"items": [{"id": 10, "name": "奖励甲", "type": "道具", "amount": 2}]},
            },
            {
                "key": "w1",
                "cycle": "weekly",
                "name": "周常一",
                "target": 3,
                "rewards": {"items": [{"id": 11, "name": "奖励乙", "type": "道具", "amount": 1}]},
            },
        )

    def claim(self, operation_id="claim", cycle=None, max_goods_num=10):
        cycles = (cycle,) if cycle else ("daily", "weekly")
        return self.app.claim_rewards(
            operation_id=operation_id,
            user_id="u",
            cycle=cycle,
            periods={"daily": "2026-09-27", "weekly": "2026-W39"},
            tasks=tuple(task for task in self.tasks() if task["cycle"] in cycles),
            max_goods_num=max_goods_num,
        )

    def quantity(self, item_id: int) -> int:
        with mysql_client.connect(self.game) as conn:
            row = conn.execute(
                "SELECT goods_num FROM back WHERE user_id='u' AND goods_id=?",
                (item_id,),
            ).fetchone()
        return int(row[0]) if row else 0

    def claimed(self, cycle: str) -> list[str]:
        with mysql_client.connect(self.player) as conn:
            value = conn.execute(
                f"SELECT {cycle}_claimed FROM xiuxian_tasks WHERE user_id='u'"
            ).fetchone()[0]
        return json.loads(value)


if __name__ == "__main__":
    unittest.main()
