from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.natal_treasure.transaction_service import NatalTrainingService
from tests.test_db_backend import db_backend


class NatalTrainingServiceTests(unittest.TestCase):


    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 10_000_000))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO natal_treasure VALUES (%s, %s, %s, %s, %s)", ("user", 1, 0, 0, 100))
        self.service = NatalTrainingService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def train(self, operation_id, amount=5):
        return self.service.train(operation_id, "user", amount, base_cost=1_000_000,
                                  growth_rate=0.5, max_level=10,
                                  max_exp_base=100, max_exp_growth=50)

    def state(self):
        with db_backend.connection(self.game) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT level, exp, max_exp FROM natal_treasure WHERE user_id=%s", ("user",)).fetchone()
        return stone, tuple(int(value) for value in row)


if __name__ == "__main__":
    unittest.main()
