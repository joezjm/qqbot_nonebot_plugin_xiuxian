import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import (
    MentorApplicationService,
    MentorBindService,
)
from tests.test_db_backend import db_backend


class MentorBindTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("DELETE FROM mentor_bind_operations")
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES (%s,%s)",
                [("m", "洞虚境"), ("a", "筑基境"), ("x", "筑基境")],
            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO mentor VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [
                    ("m", None, "[]", None, None, "{}", "[]", None, 0),
                    ("a", None, "[]", None, None, "{}", "[]", None, 0),
                    ("x", None, "[]", None, None, "{}", "[]", None, 0),
                ],
            )
        self.service = MentorBindService(self.game, self.player)
        self.invite = {("m", "a", "invite-1")}

    def tearDown(self):
        self.temp.cleanup()

    def call(self, operation="op", max_apprentices=5, invite_id="invite-1", bind_time="2026-07-13 12:00:00"):
        return self.service.apply(
            operation,
            "m",
            "a",
            invite_id,
            bind_time=bind_time,
            expected_mentor_level="洞虚境",
            expected_apprentice_level="筑基境",
            max_apprentices=max_apprentices,
            history_limit=50,
            mentor_desc="收徒",
            apprentice_desc="拜师",
            invitation_validator=lambda m, a, i: (m, a, i) in self.invite,
            now=datetime(2026, 7, 13, 12, 0, 0),
        )


if __name__ == "__main__":
    unittest.main()
