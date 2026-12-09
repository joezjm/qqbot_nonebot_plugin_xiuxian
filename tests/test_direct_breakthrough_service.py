from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    BreakthroughService,
)
from tests.test_db_backend import db_backend


class DirectBreakthroughServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "breakthrough.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES "
                "(%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                ("user-1", "筑基境初期", 10000, 5000, 10000, 1000, 10000, 5, None),
            )
        self.service = BreakthroughService(self.database)
        self.occurred_at = datetime(2026, 7, 10, 12, 0, 0)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self):
        with db_backend.connection(self.database) as conn:
            return tuple(
                conn.execute(
                    "SELECT level, exp, hp, mp, atk, power, level_up_rate, "
                    "level_up_cd FROM user_xiuxian WHERE user_id=%s",
                    ("user-1",),
                ).fetchone()
            )


if __name__ == "__main__":
    unittest.main()
