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


class SectMemberRemovalTests(unittest.TestCase):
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
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s)",
                [
                    ("owner", 1, 0, "宗主", 100),
                    ("elder", 1, 2, "长老", 80),
                    ("member", 1, 5, "弟子", 60),
                    ("peer", 1, 2, "同阶", 40),
                    ("outsider", 2, 5, "外宗弟子", 20),
                    ("wanderer", None, None, "散修", 0),
                ],
            )
            conn.executemany(
                "INSERT INTO sects VALUES (%s, %s)",
                [(1, "青云宗"), (2, "天音寺")],
            )
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self, user_id: str):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(
                "SELECT sect_id, sect_position, sect_contribution "
                "FROM user_xiuxian WHERE user_id=%s",
                (user_id,),
            ).fetchone()
        return tuple(row) if row else None


if __name__ == "__main__":
    unittest.main()
