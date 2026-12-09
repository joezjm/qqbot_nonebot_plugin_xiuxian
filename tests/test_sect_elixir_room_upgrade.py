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


class SectElixirRoomUpgradeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect-elixir-room.sqlite3"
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
                "INSERT INTO sects VALUES (%s, %s, %s, %s, %s)",
                (1, "owner", 1, 1000, 2000),
            )
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self):
        with db_backend.connection(self.database) as conn:
            return tuple(
                conn.execute(
                    "SELECT elixir_room_level, sect_used_stone, sect_scale "
                    "FROM sects WHERE sect_id=1"
                ).fetchone()
            )


if __name__ == "__main__":
    unittest.main()
