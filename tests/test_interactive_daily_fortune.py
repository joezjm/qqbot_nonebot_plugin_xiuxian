from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.interactive.transaction_service import (
    InteractiveDailyFortuneService,
)
from nonebot_plugin_xiuxian_2.features.interactive.migrations import apply_interactive
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class InteractiveDailyFortuneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s)",
                (("1",), ("2",)),
            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_interactive(uow)
        self.service = InteractiveDailyFortuneService(self.database)
        self.day = date(2026, 7, 14)

    def tearDown(self) -> None:
        self.temp.cleanup()

    @staticmethod
    def fortune(name="吉"):
        return {
            "type": name,
            "description": f"{name}签文",
            "stars": "*****",
        }

    def resolve(self, operation="fortune", user_id="1", factory=None, **changes):
        values = dict(
            operation_id=operation,
            user_id=user_id,
            business_date=self.day,
            create_fortune=factory or (lambda: self.fortune()),
        )
        values.update(changes)
        return self.service.resolve(**values)


if __name__ == "__main__":
    unittest.main()
