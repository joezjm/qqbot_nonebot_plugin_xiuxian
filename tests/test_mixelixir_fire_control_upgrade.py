from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import (
    MixelixirFireControlUpgradeService,
)
from tests.test_db_backend import db_backend


class MixelixirFireControlUpgradeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("user", 5000))
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO mix_elixir_info VALUES (%s,%s,%s)", ("user", "0", "900"))
        self.service = MixelixirFireControlUpgradeService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.game) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            mix = conn.execute(
                f"SELECT {db_backend.quote_ident('丹药控火')},{db_backend.quote_ident('炼丹经验')} "
                "FROM mix_elixir_info WHERE user_id=%s",
                ("user",),
            ).fetchone()
        return stone, int(mix[0]), int(mix[1])

    def upgrade(self, operation_id="upgrade", level=0, experience=900, stone=5000, next_level=1, cost=100):
        return self.service.upgrade(operation_id, "user", level, experience, stone, next_level, cost)


if __name__ == "__main__":
    unittest.main()
