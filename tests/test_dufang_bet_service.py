from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dufang.transaction_service import DufangBetService
from tests.test_db_backend import db_backend


class DufangBetServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("user", 1000))
        self.service = DufangBetService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def state(self):
        with db_backend.connection(self.game) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
            bets = int(conn.execute("SELECT COUNT(*) FROM dufang_bets").fetchone()[0]) if conn.table_exists("dufang_bets") else 0
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT count,total_cost FROM unseal_data WHERE user_id=%s", ("user",)).fetchone() if conn.table_exists("unseal_data") else None
        return stone, bets, None if row is None else (int(row[0]), int(row[1]))


if __name__ == "__main__":
    unittest.main()
