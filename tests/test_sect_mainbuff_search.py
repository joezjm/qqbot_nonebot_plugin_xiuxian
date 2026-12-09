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


class SectMainbuffSearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect-mainbuff.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s)",
                ("owner", 1, 0),
            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s)",
                ("member", 1, 3),
            )
            conn.execute(
                "INSERT INTO sects VALUES (%s, %s, %s, %s, %s, %s)",
                (1, "owner", 1000, 2000, "[101]", "[201]"),
            )
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self):
        with db_backend.connection(self.database) as conn:
            return tuple(
                conn.execute(
                    "SELECT sect_used_stone, sect_materials, mainbuff, secbuff "
                    "FROM sects WHERE sect_id=1"
                ).fetchone()
            )

    def apply(self, operation_id="search-1", **overrides):
        values = {
            "actor_id": "owner",
            "sect_id": 1,
            "buff_type": "main",
            "expected_value": "[101]",
            "new_value": "[101,102]",
            "stone_cost": 100,
            "materials_cost": 200,
        }
        values.update(overrides)
        return self.service.apply_buff_search(operation_id, **values)


if __name__ == "__main__":
    unittest.main()
