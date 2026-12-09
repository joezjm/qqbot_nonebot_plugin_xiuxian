from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectOwnerInheritService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_owner_inherit import (
    SectOwnerInheritService as CompatibilitySectOwnerInheritService,
)
from tests.test_db_backend import db_backend


class SectOwnerInheritServiceTests(unittest.TestCase):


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
            conn.execute(
                "INSERT INTO sects VALUES (%s, %s, %s, %s, %s)",
                (1, "青云宗", None, 0, 1),
            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s)",
                ("vice", 1, 1, "副宗主", 50),
            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s)",
                ("elder", 1, 2, "长老", 100),
            )
        self.service = SectOwnerInheritService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()


if __name__ == "__main__":
    unittest.main()
