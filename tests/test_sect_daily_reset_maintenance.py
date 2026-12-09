from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectDailyResetResult,
    SectDailyResetMaintenanceService,
    SectMaintenanceOutcome,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_daily_maintenance import (
    SectDailyResetResult as CompatibilitySectDailyResetResult,
    SectDailyResetMaintenanceService as CompatibilitySectDailyResetMaintenanceService,
    SectMaintenanceOutcome as CompatibilitySectMaintenanceOutcome,
)
from tests.test_db_backend import db_backend


class SectDailyResetMaintenanceTests(unittest.TestCase):


    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect-daily-reset.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s)",
                (("u1", 3, 1), ("u2", 5, 1)),
            )
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO sects VALUES (%s, %s, %s, %s, %s)",
                (
                    (1, "富宗", "owner1", 2, 700),
                    (2, "降级宗", "owner2", 2, 500),
                    (3, "失效宗", "owner3", 1, 100),
                    (4, "无丹房", "owner4", 0, 900),
                    (5, "无主宗", None, 2, 900),
                ),
            )
        self.service = SectDailyResetMaintenanceService(self.database)
        self.costs = {1: 200, 2: 600}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def users(self):
        with db_backend.connection(self.database) as conn:
            return [tuple(row) for row in conn.execute(
                "SELECT sect_task, sect_elixir_get FROM user_xiuxian ORDER BY user_id"
            )]

    def sects(self):
        with db_backend.connection(self.database) as conn:
            return [tuple(row) for row in conn.execute(
                "SELECT sect_id, elixir_room_level, sect_materials FROM sects ORDER BY sect_id"
            )]


if __name__ == "__main__":
    unittest.main()
