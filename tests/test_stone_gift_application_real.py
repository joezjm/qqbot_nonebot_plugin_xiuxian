from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from contextlib import ExitStack
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.features.stone_gift.application import StoneGiftApplication
from nonebot_plugin_xiuxian_2.features.stone_gift.migrations import apply_stone_gift, apply_stone_gift_limits
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database.ledger import request_hash
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 13, 0, 0, tzinfo=timezone.utc)


class StoneGiftApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "stone-gift.sqlite3"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("DROP TABLE user_xiuxian")
            uow.execute("INSERT INTO user_xiuxian VALUES (?, ?, ?, ?)", ("sender", "甲", "江湖好手", 1000))
            uow.execute("INSERT INTO user_xiuxian VALUES (?, ?, ?, ?)", ("recipient", "乙", "江湖好手", 100))
            apply_platform_schema(uow)
            apply_stone_gift(uow)
            apply_stone_gift_limits(uow)
        self.application = StoneGiftApplication(self.database, clock=FixedClock())

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _balances(self) -> tuple[int, int]:
        with DatabaseUnitOfWork(self.database) as uow:
            rows = uow.query_all("SELECT user_id, stone FROM user_xiuxian ORDER BY user_id")
        values = {str(row["user_id"]): int(row["stone"]) for row in rows}
        return values["sender"], values["recipient"]


    def _drop_rejection_trigger(self):
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("DROP TABLE user_xiuxian")


if __name__ == "__main__":
    unittest.main()
