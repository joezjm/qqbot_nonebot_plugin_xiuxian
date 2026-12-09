from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectMembershipService
from tests.test_db_backend import db_backend


class SectCreationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)", ("user", None, None, 1000))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", (1, "已有宗门", "owner", 0, 0, 1, 0, 0))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def user_state(self):
        with db_backend.connection(self.database) as conn:
            return tuple(conn.execute("SELECT sect_id, sect_position, stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone())


if __name__ == "__main__":
    unittest.main()
