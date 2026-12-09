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


class SectPracticeUpgradeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect-practice.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 1, 1000, 2, 3, 4),
            )
            conn.execute("INSERT INTO sects VALUES (%s, %s)", (1, 5000))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute(
                "SELECT stone, atkpractice FROM user_xiuxian WHERE user_id=%s",
                ("user",),
            ).fetchone()
            materials = conn.execute(
                "SELECT sect_materials FROM sects WHERE sect_id=%s", (1,)
            ).fetchone()[0]
            return int(user[0]), int(user[1]), int(materials)


    def scalar_materials(self):
        with db_backend.connection(self.database) as conn:
            return int(
                conn.execute(
                    "SELECT sect_materials FROM sects WHERE sect_id=%s", (1,)
                ).fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
