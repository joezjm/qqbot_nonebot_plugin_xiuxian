import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import MentorApplicationService
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import MentorBindService
from tests.test_db_backend import db_backend


class MentorApplicationLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.executemany("INSERT INTO user_xiuxian VALUES(%s,%s)", [("m", "洞虚境"), ("a", "筑基境")])
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany("INSERT INTO mentor VALUES(%s,NULL,'[]',NULL,NULL,'{}','[]',NULL,0,'off')", [("m",), ("a",)])
        self.apps = MentorApplicationService(self.player)
        self.bind = MentorBindService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
