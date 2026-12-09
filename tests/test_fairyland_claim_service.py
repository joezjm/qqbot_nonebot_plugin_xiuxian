from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    FairylandClaimService,
)
from tests.test_db_backend import db_backend


class FairylandClaimServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        self.service = FairylandClaimService(self.database)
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

    @staticmethod
    def grant(data, minutes, **kwargs):
        data["tianti_hp"] = int(data["tianti_hp"]) + minutes
        return {"status": "ok", "real_gain": minutes, "new_hp": data["tianti_hp"], "sect_bonus": 0.1}

    def claim(self, operation_id="claim-1", day="2026-07-12", level=2, minutes=45):
        with patch(
            "nonebot_plugin_xiuxian_2.compatibility.legacy_sect_fairyland_claim.grant_tianti_settle_minutes",
            side_effect=self.grant,
        ):
            return self.service.claim(operation_id, "user", "sect", day, level, minutes)

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
