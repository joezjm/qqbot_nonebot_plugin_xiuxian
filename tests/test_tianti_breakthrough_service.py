from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.tianti.transaction_service import (
    TiantiBreakthroughService,
)
from tests.test_db_backend import db_backend


class TiantiBreakthroughServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        self.service = TiantiBreakthroughService(self.database)
        self.default_data = {
            "tianti_level": "初境", "tianti_hp": 200,
            "last_settle_time": None, "medicine_last_time": None,
            "medicine_end_time": None, "medicine_effect": 0.0,
            "medicine_name": "", "opened_qiaoxue": [],
            "opened_qiaoxue_detail": [], "qiaoxue_stage_opened": {},
        }
        self.service._manager._default = lambda: dict(self.default_data)
        self.service._manager._clean_user_data = lambda data: {**self.default_data, **data}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def attempt(self, operation_id="break-1", cultivation_rank=1, success=True):
        with patch(
            "nonebot_plugin_xiuxian_2.features.tianti.transaction_service.get_next_tianti_level_name",
            return_value="次境",
        ), patch(
            "nonebot_plugin_xiuxian_2.features.tianti.transaction_service.get_tianti_level_data",
            return_value={"need_hp": 100, "min_xx_level": "筑基"},
        ), patch(
            "nonebot_plugin_xiuxian_2.features.tianti.transaction_service.get_tianti_level_index",
            return_value=2,
        ):
            return self.service.attempt(
                operation_id, "user", cultivation_rank=cultivation_rank, roll_success=success
            )

    def state(self):
        with db_backend.connection(self.database) as conn:
            if not conn.table_exists("tianti_info"):
                return None
            row = conn.execute(
                "SELECT tianti_level, tianti_hp FROM tianti_info WHERE user_id=%s", ("user",)
            ).fetchone()
            return (str(row[0]), int(row[1])) if row else None


if __name__ == "__main__":
    unittest.main()
