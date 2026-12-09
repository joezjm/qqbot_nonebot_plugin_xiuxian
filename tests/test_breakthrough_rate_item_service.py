from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.back.transaction_service import (
    BreakthroughRateItemService,
)
from tests.test_db_backend import db_backend


class BreakthroughRateItemServiceTests(unittest.TestCase):
    def test_back_util_defers_breakthrough_rate_item_service_construction(self):
        from nonebot_plugin_xiuxian_2.features.back.presentation import back_util

        self.assertIsNone(back_util._breakthrough_rate_item_service_instance)

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "breakthrough-rate-item.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 12)
            )
            conn.execute(
                "INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 15151, 3, 2, 1, 4),
            )
        self.service = BreakthroughRateItemService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            rate = conn.execute(
                "SELECT level_up_rate FROM user_xiuxian WHERE user_id=%s", ("user",)
            ).fetchone()[0]
            item = conn.execute(
                "SELECT goods_num, bind_num, day_num, all_num FROM back "
                "WHERE user_id=%s AND goods_id=%s",
                ("user", 15151),
            ).fetchone()
            operation_count = (
                conn.execute(
                    "SELECT COUNT(*) FROM breakthrough_rate_item_operations"
                ).fetchone()[0]
                if conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                    ("breakthrough_rate_item_operations",),
                ).fetchone()
                else 0
            )
        return int(rate), tuple(map(int, item)), int(operation_count)

    def test_use_consumes_elixir_and_increases_rate_atomically(self) -> None:
        result = self.service.apply("rate-1", "user", 15151, 2, 10)

        self.assertEqual(result.status, "applied")
        self.assertEqual(self.state(), (22, (1, 0, 3, 6), 1))

    def test_duplicate_does_not_consume_or_increase_twice(self) -> None:
        first = self.service.apply("rate-repeat", "user", 15151, 1, 5)
        second = self.service.apply("rate-repeat", "user", 15151, 3, 99)

        self.assertEqual((first.status, second.status), ("applied", "duplicate"))
        self.assertEqual((second.quantity, second.rate_gain), (1, 5))
        self.assertEqual(self.state(), (17, (2, 1, 2, 5), 1))

    def test_insufficient_elixir_leaves_rate_unchanged(self) -> None:
        result = self.service.apply("rate-poor", "user", 15151, 4, 20)

        self.assertEqual(result.status, "item_insufficient")
        self.assertEqual(self.state(), (12, (3, 2, 1, 4), 0))


if __name__ == "__main__":
    unittest.main()
