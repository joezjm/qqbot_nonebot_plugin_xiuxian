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


class SectRenameTests(unittest.TestCase):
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
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("owner", 1, 0))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s)", ("member", 1, 3))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s, %s)", (1, "青云宗", "owner", 1000))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s, %s)", (2, "天音寺", "other", 1000))
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s)", ("owner", 1999, 2, 1))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self) -> tuple[str, int, int, int]:
        with db_backend.connection(self.database) as conn:
            sect = conn.execute(
                "SELECT sect_name, sect_used_stone FROM sects WHERE sect_id=%s", (1,)
            ).fetchone()
            card = conn.execute(
                "SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("owner", 1999),
            ).fetchone()
        return str(sect[0]), int(sect[1]), int(card[0]), int(card[1])

    def operation_count(self) -> int:
        with db_backend.connection(self.database) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("sect_rename_operations",),
            ).fetchone()
            if exists is None:
                return 0
            return int(
                conn.execute("SELECT COUNT(*) FROM sect_rename_operations").fetchone()[0]
            )


if __name__ == "__main__":
    unittest.main()
