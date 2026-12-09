from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.natal_treasure.transaction_service import EngravingService
from tests.test_db_backend import db_backend


class EngravingServiceTests(unittest.TestCase):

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
            conn.execute("INSERT INTO natal_treasure VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", ("user", 1, 1, 0.1, 1, 0, 0, 0, 0, 0, 0))
        self.service = EngravingService(self.game, self.player)
        self.configs = {1: (0.1, 0.2), 2: (0.3, 0.4), 3: (0.5, 0.6)}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def engrave(self, operation_id, seed=5):
        return self.service.engrave(operation_id, "user", 20009, 1, 3,
                                    self.configs, {2}, seed)

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = int(conn.execute("SELECT goods_num FROM back WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT effect2_type, effect2_base_value, effect2_level FROM natal_treasure WHERE user_id=%s", ("user",)).fetchone()
        return item, (int(row[0]), float(row[1]), int(row[2]))


if __name__ == "__main__":
    unittest.main()
