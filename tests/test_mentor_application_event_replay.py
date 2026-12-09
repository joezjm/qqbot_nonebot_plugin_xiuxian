import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import (
    MentorApplicationService,
)
from tests.test_db_backend import db_backend


class MentorApplicationEventReplayTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.player = Path(self.temp.name) / "player.db"
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO mentor VALUES(%s,'off',NULL,NULL)",
                [("m",), ("n",), ("a",), ("b",)],
            )
        self.service = MentorApplicationService(self.player)

    def tearDown(self):
        self.temp.cleanup()

    def status(self, invite_id):
        with db_backend.connection(self.player) as conn:
            row = conn.execute(
                "SELECT status FROM mentor_applications WHERE invite_id=%s",
                (invite_id,),
            ).fetchone()
        return None if row is None else str(row[0])


if __name__ == "__main__":
    unittest.main()
