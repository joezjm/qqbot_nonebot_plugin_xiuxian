from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_stone_gift import (
    StoneGiftService,
)
from tests.test_db_backend import db_backend


class StoneGiftServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "stone-gift.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("sender", 1000))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("recipient", 100))
        self.service = StoneGiftService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def balances(self) -> tuple[int, int]:
        with db_backend.connection(self.database) as conn:
            rows = conn.execute(
                "SELECT user_id, stone FROM user_xiuxian ORDER BY user_id"
            ).fetchall()
        values = {str(user_id): int(stone) for user_id, stone in rows}
        return values["sender"], values["recipient"]

    def operation_count(self) -> int:
        with db_backend.connection(self.database) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("stone_gift_operations",),
            ).fetchone()
            if exists is None:
                return 0
            return int(
                conn.execute("SELECT COUNT(*) FROM stone_gift_operations").fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
