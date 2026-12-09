from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.tianti.transaction_service import (
    StoneTrainingService,
)
from tests.test_db_backend import db_backend


class StoneTrainingServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("user", 1000))
        self.service = StoneTrainingService(self.game_database, self.player_database)
        self.default_data = {
            "tianti_level": "初境", "tianti_hp": 10, "last_settle_time": None,
            "medicine_last_time": None, "medicine_end_time": None,
            "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [],
            "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
        }
        self.service._manager._default = lambda: dict(self.default_data)
        self.service._manager._clean_user_data = lambda data: {**self.default_data, **data}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def stone(self) -> int:
        with db_backend.connection(self.game_database) as conn:
            return int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])

    def tianti_hp(self):
        with db_backend.connection(self.player_database) as conn:
            if not conn.table_exists("tianti_info"):
                return None
            row = conn.execute("SELECT tianti_hp FROM tianti_info WHERE user_id=%s", ("user",)).fetchone()
            return int(row[0]) if row else None

    def train(self, operation_id="stone-training-1", requested_stone=100, cap=1000):
        with patch(
            "nonebot_plugin_xiuxian_2.features.tianti.transaction_service.get_tianti_cap",
            return_value=cap,
        ):
            return self.service.train(operation_id, "user", requested_stone)


if __name__ == "__main__":
    unittest.main()
