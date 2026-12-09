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


class ContinuousBreakthroughServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "continuous.sqlite3"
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
        self.occurred_at = datetime(2026, 7, 11, 12, 0, 0)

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

    def apply(self, operation_id="continuous-1", **overrides):
        values = {
            "user_id": "user-1",
            "expected_level": "筑基境初期",
            "expected_exp": 10000,
            "expected_hp": 5000,
            "expected_mp": 10000,
            "expected_rate": 5,
            "final_level": "筑基境初期",
            "final_exp": 7000,
            "final_hp": 3500,
            "final_mp": 7000,
            "final_rate": 11,
            "attempts": 3,
            "fail_count": 3,
            "exp_loss": 3000,
            "occurred_at": self.occurred_at,
        }
        values.update(overrides)
        return self.service.apply_continuous(operation_id, **values)


if __name__ == "__main__":
    unittest.main()
