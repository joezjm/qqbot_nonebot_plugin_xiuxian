import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import (
    MentorApplicationService,
)
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import (
    MentorBindService,
)
from tests.test_db_backend import db_backend


class MentorProtectionTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s)",
                [
                    ("m", "洞虚境"),
                    ("n", "洞虚境"),
                    ("a", "筑基境"),
                    ("b", "筑基境"),
                    ("c", "筑基境"),
                    ("d", "筑基境"),
                ],
            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO mentor VALUES(%s,NULL,%s,NULL,NULL,'{}',%s,NULL,0,%s,NULL,NULL)",
                [
                    ("m", '["kept"]', '["history"]', "off"),
                    ("n", "[]", "[]", "off"),
                    ("a", "[]", "[]", "off"),
                    ("b", "[]", "[]", "off"),
                    ("c", "[]", "[]", "off"),
                    ("d", "[]", "[]", "off"),
                ],
            )
        self.applications = MentorApplicationService(self.player)
        self.bind = MentorBindService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def bind_application(self, operation="bind", invite_id="invite"):
        return self.bind.apply(
            operation,
            "m",
            "a",
            invite_id,
            bind_time="1970-01-01 00:02:00",
            expected_mentor_level="洞虚境",
            expected_apprentice_level="筑基境",
            max_apprentices=5,
            history_limit=50,
            mentor_desc="收徒",
            apprentice_desc="拜师",
            now=datetime.fromtimestamp(120),
        )

    def application_statuses(self):
        with db_backend.connection(self.player) as conn:
            return dict(conn.execute(
                "SELECT invite_id,status FROM mentor_applications ORDER BY invite_id"
            ).fetchall())


if __name__ == "__main__":
    unittest.main()
