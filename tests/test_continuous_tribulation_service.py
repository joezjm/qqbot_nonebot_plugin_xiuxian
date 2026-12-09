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


class ContinuousTribulationServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "continuous-tribulation.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES "
                "(%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                ("user-1", "筑基境初期", 10000, 5000, 10000, 1000, 10000, 5, None),
            )
            conn.execute(
                "INSERT INTO back (user_id, goods_id, goods_type, goods_num, bind_num) "
                "VALUES (%s, %s, %s, %s, %s)",
                ("user-1", 1999, "丹药", 5, 2),
            )
        self.service = BreakthroughService(self.database)
        self.occurred_at = datetime(2026, 7, 11, 12, 0, 0)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = tuple(
                conn.execute(
                    "SELECT level, exp, hp, mp, atk, power, level_up_rate "
                    "FROM user_xiuxian WHERE user_id=%s",
                    ("user-1",),
                ).fetchone()
            )
            item = tuple(
                conn.execute(
                    "SELECT goods_num, day_num, all_num, bind_num FROM back "
                    "WHERE user_id=%s AND goods_id=%s",
                    ("user-1", 1999),
                ).fetchone()
            )
            return user, item

    def apply(self, operation_id="continuous-dr", **overrides):
        values = {
            "user_id": "user-1",
            "expected_level": "筑基境初期",
            "expected_exp": 10000,
            "expected_hp": 5000,
            "expected_mp": 10000,
            "expected_rate": 5,
            "final_level": "筑基境初期",
            "final_exp": 10000,
            "final_rate": 11,
            "attempts": 3,
            "fail_count": 3,
            "item_id": 1999,
            "item_count": 3,
            "exp_gain": 0,
            "occurred_at": self.occurred_at,
        }
        values.update(overrides)
        return self.service.apply_continuous_tribulation(operation_id, **values)


if __name__ == "__main__":
    unittest.main()
