from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dufang.transaction_service import (
    DufangShareSettlementService,
)
from tests.test_db_backend import db_backend


class DufangShareSettlementTests(unittest.TestCase):


    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s,%s)",
                (
                    ("source", "发起者", 1000),
                    ("u1", "甲", 100),
                    ("u2", "乙", 20),
                    ("u3", "丙", 0),
                ),
            )
        self.service = DufangShareSettlementService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def settle(
        self,
        operation="share",
        event_type="profit",
        title="福泽共享",
        amount=30,
        recipients=(("u1", "甲"), ("u2", "乙")),
        **kwargs,
    ):
        return self.service.settle(
            operation,
            "source",
            event_type,
            title,
            "冻结的共享事件",
            amount,
            12,
            recipients,
            "2026-07-14 07:00:00",
            **kwargs,
        )

    def stones(self):
        with db_backend.connection(self.game) as conn:
            return {
                str(row[0]): int(row[1])
                for row in conn.execute(
                    "SELECT user_id,stone FROM user_xiuxian ORDER BY user_id"
                ).fetchall()
            }

    def sharing_stats(self):
        with db_backend.connection(self.player) as conn:
            if not conn.table_exists("unseal_data"):
                return {}
            return {
                str(row[0]): tuple(int(value or 0) for value in row[1:])
                for row in conn.execute(
                    "SELECT user_id,shared_profit,shared_loss,received_profit,received_loss "
                    "FROM unseal_data ORDER BY user_id"
                ).fetchall()
            }

    def economy_rows(self):
        with db_backend.connection(self.game) as conn:
            return [
                (str(row[0]), str(row[1]), int(row[2]), str(row[3]))
                for row in conn.execute(
                    "SELECT user_id,action,stone_delta,trace_id FROM economy_log ORDER BY id"
                ).fetchall()
            ]


if __name__ == "__main__":
    unittest.main()
