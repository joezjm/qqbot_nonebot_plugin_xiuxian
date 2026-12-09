from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.natal_treasure.transaction_service import EffectUpgradeService
from tests.test_db_backend import db_backend


class EffectUpgradeServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES (%s, %s, %s)", ("user", 20009, 2))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO natal_treasure VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", ("user", 1, 11, 1, 12, 1, 13, 3))
        self.service = EffectUpgradeService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def upgrade(self, operation_id, seed=7):
        return self.service.upgrade(operation_id, "user", 20009, 1, 3, 10, seed)

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = int(conn.execute("SELECT goods_num FROM back WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            levels = tuple(int(value) for value in conn.execute("SELECT effect1_level, effect2_level, effect3_level FROM natal_treasure WHERE user_id=%s", ("user",)).fetchone())
        return item, levels


if __name__ == "__main__":
    unittest.main()
