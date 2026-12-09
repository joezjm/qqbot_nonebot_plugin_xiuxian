from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.stone_gift.application import StoneGiftApplication
from nonebot_plugin_xiuxian_2.features.stone_gift.migrations import apply_stone_gift, apply_stone_gift_limits


class StoneGiftApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.database = Path(self.directory.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES (?, ?)", ("sender", 1000))
            uow.execute("INSERT INTO user_xiuxian VALUES (?, ?)", ("recipient", 100))
            apply_platform_schema(uow)
            apply_stone_gift(uow)
            apply_stone_gift_limits(uow)
        self.application = StoneGiftApplication(self.database)

    def tearDown(self) -> None:
        self.directory.cleanup()

    def balances(self) -> tuple[int, int]:
        with DatabaseUnitOfWork(self.database) as uow:
            rows = uow.query_all("SELECT user_id, stone FROM user_xiuxian ORDER BY user_id")
        values = {str(row["user_id"]): int(row["stone"]) for row in rows}
        return values["sender"], values["recipient"]


if __name__ == "__main__":
    unittest.main()
