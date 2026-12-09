from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.back.transaction_service import (
    ThreeCultivationPillService,
)
from tests.test_db_backend import db_backend


class ThreeCultivationPillServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "three-cultivation-pill.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 1000, 200, 600, 100, 1500),
            )
            conn.execute(
                "INSERT INTO back VALUES (%s, %s, %s, %s)",
                ("user", 20022, 3, 2),
            )
        self.service = ThreeCultivationPillService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute(
                "SELECT exp, hp, mp, atk, power FROM user_xiuxian WHERE user_id=%s",
                ("user",),
            ).fetchone()
            item = conn.execute(
                "SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("user", 20022),
            ).fetchone()
            operation_count = (
                conn.execute(
                    "SELECT COUNT(*) FROM three_cultivation_pill_operations"
                ).fetchone()[0]
                if conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                    ("three_cultivation_pill_operations",),
                ).fetchone()
                else 0
            )
        return tuple(map(int, user)), tuple(map(int, item)), int(operation_count)


if __name__ == "__main__":
    unittest.main()
