from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.activity.migrations import apply_activity_state_schema
from nonebot_plugin_xiuxian_2.features.activity.sign_settlement_repository import ActivitySignSettlementSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class ActivitySignSettlementRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            uow.execute("INSERT INTO user_xiuxian VALUES('u',10)")
            uow.execute(
                "INSERT INTO activity_user(user_id,sign_days,last_sign_date,total_sign_days) "
                "VALUES('u',2,'2026-10-05',5)"
            )
        self.repository = ActivitySignSettlementSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def settle(self, operation_id: str = "sign-1", **changes):
        values = {
            "operation_id": operation_id,
            "user_id": "u",
            "sign_date": "2026-10-06",
            "expected_sign_days": 2,
            "expected_total_sign_days": 5,
            "daily_rewards": ({"type": "stone", "quantity": 50},
                              {"type": "道具", "id": 101, "name": "签到令", "quantity": 2}),
            "milestone_rewards": ({"type": "stone", "quantity": 30},),
            "max_goods_num": 100,
            "daily_reward_text": "灵石x50,签到令x2",
            "milestone_reward_text": "灵石x30",
        }
        values.update(changes)
        return self.repository.settle(**values)


if __name__ == "__main__":
    unittest.main()
