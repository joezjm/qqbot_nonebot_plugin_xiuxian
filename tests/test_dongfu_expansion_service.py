from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import (
    DongfuExpansionService,
)
from tests.test_db_backend import db_backend


class DongfuExpansionServiceTests(unittest.TestCase):


    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "xiuxian.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user-1", 100))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s)", ("user-1", 21008, 10))
        with db_backend.transaction(self.player_database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO dongfu_status VALUES (%s, %s, %s)", ("user-1", "1", "3"))
        self.service = DongfuExpansionService(self.game_database, self.player_database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    @staticmethod
    def scalar(database: Path, sql: str, params=()):
        with db_backend.connection(database) as conn:
            return conn.execute(sql, params).fetchone()[0]

    def expand(self, operation_id="dongfu-expand-1"):
        return self.service.expand(
            operation_id,
            "user-1",
            deed_id=21008,
            base_plot_count=3,
            max_plot_count=6,
            stone_cost_per_level=20,
        )


if __name__ == "__main__":
    unittest.main()
