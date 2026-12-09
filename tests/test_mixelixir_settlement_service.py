from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import (
    MixelixirSettlementService,
)
from tests.test_db_backend import db_backend


class MixelixirSettlementServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "mixelixir.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 4))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 1, "主药", "药材", 5, 0))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 2, "药引", "药材", 4, 0))
        self.service = MixelixirSettlementService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            count = int(conn.execute("SELECT mixelixir_num FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
            items = {int(row[0]): int(row[1]) for row in conn.execute("SELECT goods_id, goods_num FROM back WHERE user_id=%s", ("user",)).fetchall()}
            return count, items

    def settle(self, operation_id="settle", materials=None, quantity=3):
        return self.service.settle(
            operation_id, "user", materials or {1: 2, 2: 1}, 100, "成品丹", quantity,
            max_goods_num=999,
        )


if __name__ == "__main__":
    unittest.main()
