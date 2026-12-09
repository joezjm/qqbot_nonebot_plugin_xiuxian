import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectOpenJoinService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_join_state import (
    SectOpenJoinService as CompatibilitySectOpenJoinService,
)
from tests.test_db_backend import db_backend


class SectOpenJoinServiceTests(unittest.TestCase):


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
            conn.execute("INSERT INTO sects VALUES (1, '青云宗', 'owner', 0, 0)")
            conn.execute("INSERT INTO user_xiuxian VALUES ('owner', 1, 0)")
            conn.execute("INSERT INTO user_xiuxian VALUES ('elder', 1, 2)")
        self.service = SectOpenJoinService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def value(self, sql):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql).fetchone()[0]


if __name__ == "__main__":
    unittest.main()
