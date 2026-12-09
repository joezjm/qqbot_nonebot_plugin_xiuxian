from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.interactive.transaction_service import (
    InteractiveGreetingClaimService,
)
from nonebot_plugin_xiuxian_2.features.interactive.migrations import apply_interactive
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class InteractiveGreetingClaimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s)",
                (("1",), ("2",), ("3",)),
            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_interactive(uow)
        self.service = InteractiveGreetingClaimService(self.database)
        self.day = date(2026, 7, 14)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def claim(self, operation="greeting", user_id="1", kind="morning", **changes):
        values = dict(
            operation_id=operation,
            user_id=user_id,
            kind=kind,
            business_date=self.day,
        )
        values.update(changes)
        return self.service.claim(**values)


if __name__ == "__main__":
    unittest.main()
