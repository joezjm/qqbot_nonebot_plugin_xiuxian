from __future__ import annotations

import tempfile
import unittest
import importlib
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    BreakthroughService,
)
from tests.test_db_backend import db_backend


def test_breakthrough_facade_defers_service_construction():
    breakthrough = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.base.presentation.breakthrough_tribulation"
    )
    assert breakthrough._breakthrough_service_instance is None


class TribulationBreakthroughServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "tribulation.sqlite3"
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
                "INSERT INTO back "
                "(user_id, goods_id, goods_name, goods_type, goods_num, bind_num) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                ("user-1", 1999, "渡厄丹", "丹药", 2, 1),
            )
        self.service = BreakthroughService(self.database)
        self.occurred_at = datetime(2026, 7, 10, 12, 0, 0)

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


if __name__ == "__main__":
    unittest.main()
