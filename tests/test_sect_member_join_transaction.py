import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectMemberJoinService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_member_join import (
    SectMemberJoinService as CompatibilitySectMemberJoinService,
)
from tests.test_db_backend import db_backend


class SectMemberJoinServiceTests(unittest.TestCase):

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
            conn.execute("INSERT INTO sects VALUES (1, '青云宗', 0, 1, 0)")
            conn.execute("INSERT INTO user_xiuxian VALUES ('new', NULL, NULL)")
            for index in range(19):
                conn.execute(
                    "INSERT INTO user_xiuxian VALUES (%s, 1, 12)", (f"member-{index}",)
                )
        self.service = SectMemberJoinService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()


if __name__ == "__main__":
    unittest.main()
