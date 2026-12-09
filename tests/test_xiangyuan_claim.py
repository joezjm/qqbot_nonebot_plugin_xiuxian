from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.base.transaction_service import (
    XiangyuanSettlementService,
)
from tests.test_db_backend import db_backend


class XiangyuanClaimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("DELETE FROM back")
            conn.executemany("INSERT INTO user_xiuxian VALUES (%s,0)", (("u1",), ("u2",)))
            conn.execute(
                "SELECT 1"

            )
        self.service = XiangyuanSettlementService(self.game, self.player)
        self.legacy = {
            "last_id": 2,
            "gifts": {
                "1": {
                    "id": 1, "giver_id": "giver", "giver_name": "赠礼者",
                    "stone_amount": 100, "remaining_stone": 100,
                    "items": [{"goods_id": 101, "name": "符剑", "type": "装备", "quantity": 1}],
                    "receiver_count": 1, "received": 0, "receivers": [],
                    "create_time": "2026-07-13 12:00:00",
                }
            },
        }

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def claim(self, operation, user="u1"):
        return self.service.claim(operation, "group", 1, user, 100, (101,), 3, 1000, legacy_data=self.legacy)

    def state(self):
        with db_backend.connection(self.game) as conn:
            stones = {str(row[0]): int(row[1]) for row in conn.execute("SELECT user_id,stone FROM user_xiuxian").fetchall()}
            gift = tuple(map(int, conn.execute("SELECT remaining_stone,received FROM xiangyuan_gifts WHERE group_id='group' AND gift_id=1").fetchone()))
            item = conn.execute("SELECT user_id,goods_num,bind_num FROM back WHERE goods_id=101").fetchall()
            receivers = int(conn.execute("SELECT COUNT(*) FROM xiangyuan_receivers WHERE group_id='group' AND gift_id=1").fetchone()[0])
        return stones, gift, [tuple(row) for row in item], receivers


if __name__ == "__main__":
    unittest.main()
