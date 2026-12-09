from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import (
    MixelixirHarvestService,
)
from tests.test_db_backend import db_backend


class MixelixirHarvestServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("SELECT 1")
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s)", ("user",))
        with db_backend.transaction(self.player_database) as conn:
            conn.execute("SELECT 1")
            conn.execute('INSERT INTO mix_elixir_info VALUES (%s, %s)', ("user", "old"))
        self.service = MixelixirHarvestService(self.game_database, self.player_database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.game_database) as conn:
            items = {
                int(row[0]): int(row[1])
                for row in conn.execute(
                    "SELECT goods_id, goods_num FROM back WHERE user_id=%s", ("user",)
                ).fetchall()
            }
        with db_backend.connection(self.player_database) as conn:
            harvested_at = str(
                conn.execute('SELECT "收取时间" FROM mix_elixir_info WHERE user_id=%s', ("user",)).fetchone()[0]
            )
        return harvested_at, items

    def harvest(self, operation_id="harvest", expected="old", rewards=None):
        return self.service.harvest(
            operation_id,
            "user",
            expected,
            "new",
            rewards or [(1, "一号药材", 2), (2, "二号药材", 3)],
            max_goods_num=999,
        )


if __name__ == "__main__":
    unittest.main()
