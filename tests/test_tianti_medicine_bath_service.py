from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.tianti.transaction_service import (
    MedicineBathService,
)
from tests.test_db_backend import db_backend


class MedicineBathServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.player_database = root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s)", ("user", 1001, 20, 20))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s)", ("user", 1002, 10, 0))
        self.service = MedicineBathService(self.game_database, self.player_database)
        self.default_data = {
            "tianti_level": "初境", "tianti_hp": 10,
            "last_settle_time": "2026-07-12 11:00:00",
            "medicine_last_time": None, "medicine_end_time": None,
            "medicine_effect": 0.0, "medicine_name": "", "opened_qiaoxue": [],
            "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
        }
        self.service._manager._default = lambda: dict(self.default_data)
        self.service._manager._clean_user_data = lambda data: {**self.default_data, **data}
        self.now = datetime(2026, 7, 12, 12, 0, 0)
        self.plan = (
            {"item_id": 1001, "name": "药材甲", "amount": 5},
            {"item_id": 1002, "name": "药材乙", "amount": 3},
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def apply(self, operation_id="bath-1", plan=None, effect=1.5):
        settlement = {
            "status": "ok", "real_gain": 60, "new_hp": 70,
            "sect_bonus": 0.0, "spirit_vein_bonus": 0.0,
        }

        def settle(data, now_t, sect_level):
            data["tianti_hp"] = 70
            data["last_settle_time"] = now_t.strftime("%Y-%m-%d %H:%M:%S")
            return dict(settlement)

        with patch(
            "nonebot_plugin_xiuxian_2.features.tianti.transaction_service.settle_tianti_gain",
            side_effect=settle,
        ), patch(
            "nonebot_plugin_xiuxian_2.features.tianti.transaction_service.get_active_medicine_bath",
            return_value=None,
        ):
            return self.service.apply(
                operation_id, "user", plan or self.plan, effect, "午酉血火", self.now, 360
            )

    def stocks(self):
        with db_backend.connection(self.game_database) as conn:
            return [int(row[0]) for row in conn.execute(
                "SELECT goods_num FROM back WHERE user_id=%s ORDER BY goods_id", ("user",)
            ).fetchall()]

    def player_row(self):
        with db_backend.connection(self.player_database) as conn:
            if not conn.table_exists("tianti_info"):
                return None
            return conn.execute(
                "SELECT tianti_hp, medicine_effect, medicine_end_time FROM tianti_info WHERE user_id=%s",
                ("user",),
            ).fetchone()


if __name__ == "__main__":
    unittest.main()
