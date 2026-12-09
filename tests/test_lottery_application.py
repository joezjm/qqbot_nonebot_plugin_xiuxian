from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.sign_in.lottery_application import LotteryApplication
from nonebot_plugin_xiuxian_2.features.sign_in.lottery_repository import LotteryRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 9, 13, tzinfo=timezone.utc)


class Random:
    def randint(self, lower: int, upper: int) -> int:
        return 1666


class LotteryApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES (?, ?, ?)", ("u1", "甲", 100))
            LotteryRepository.ensure_schema(uow)
        self.app = LotteryApplication(str(self.database), clock=Clock(), random_source=Random())

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
