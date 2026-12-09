from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.interactive.transaction_service import (
    InteractiveExpDailyRewardService,
)
from nonebot_plugin_xiuxian_2.features.interactive.migrations import apply_interactive
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class InteractiveExpDailyRewardServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s,%s)", ("u1", 100_000, "练气境初期"))
        with DatabaseUnitOfWork(self.database) as uow:
            apply_interactive(uow)
        self.service = InteractiveExpDailyRewardService(self.database)
        self.day = date(2026, 7, 14)
        self.grant_operation = self._operation_for(True)
        self.refuse_operation = self._operation_for(False)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _operation_for(self, granted: bool) -> str:
        for index in range(100):
            operation_id = f"exp-{granted}-{index}"
            if self.service._fixed_roll(operation_id)[0] is granted:
                return operation_id
        raise AssertionError("unable to find deterministic operation")

    def settle(self, operation_id=None, **overrides):
        values = {
            "operation_id": operation_id or self.grant_operation,
            "user_id": "u1",
            "expected_exp": 100_000,
            "expected_level": "练气境初期",
            "rank_value": 69,
            "business_date": self.day,
        }
        values.update(overrides)
        return self.service.settle(**values)


if __name__ == "__main__":
    unittest.main()
