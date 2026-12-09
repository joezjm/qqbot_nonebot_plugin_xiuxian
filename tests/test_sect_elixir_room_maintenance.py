from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectMembershipService,
)
from tests.test_db_backend import db_backend


class SectElixirRoomMaintenanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect-maintenance.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO sects VALUES (%s, %s, %s, %s, %s)",
                (
                    (1, "青云宗", "owner", 2, 1000),
                    (2, "贫宗", "poor", 2, 100),
                    (3, "空丹房", "empty", 0, 1000),
                ),
            )
        self.service = SectMembershipService(self.database)
        self.costs = {1: 200, 2: 600}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def materials(self, sect_id: int) -> int:
        with db_backend.connection(self.database) as conn:
            return int(
                conn.execute(
                    "SELECT sect_materials FROM sects WHERE sect_id=%s", (sect_id,)
                ).fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
