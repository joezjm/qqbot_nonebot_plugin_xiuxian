from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectDisbandResult,
    SectDisbandService,
    SectInactiveDisbandResult,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_disband import (
    SectDisbandResult as CompatibilitySectDisbandResult,
    SectDisbandService as CompatibilitySectDisbandService,
    SectInactiveDisbandResult as CompatibilitySectInactiveDisbandResult,
)
from tests.test_db_backend import db_backend


class SectDisbandServiceTests(unittest.TestCase):


    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO sects VALUES (1, '青云宗', 'owner')")
            conn.execute("INSERT INTO user_xiuxian VALUES ('owner', 1, 0, 100)")
            conn.execute("INSERT INTO user_xiuxian VALUES ('elder', 1, 2, 80)")
            conn.execute("INSERT INTO user_xiuxian VALUES ('outsider', NULL, NULL, 30)")
        self.service = SectDisbandService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()


if __name__ == "__main__":
    unittest.main()
