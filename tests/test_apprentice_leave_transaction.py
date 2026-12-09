import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import ApprenticeLeaveService
from tests.test_db_backend import db_backend


class ApprenticeLeaveTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); root = Path(self.temp.name)
        self.game, self.player = root / "g.db", root / "p.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES ('a','化神境')")
        with db_backend.transaction(self.player) as conn:
            conn.executemany("INSERT INTO mentor VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", [
                ("m", None, '["a"]', None, "{}", "[]", None, 0),
                ("a", "m", "[]", None, "{}", "[]", "old", 2),
            ])
        self.service = ApprenticeLeaveService(self.game, self.player)

    def tearDown(self): self.temp.cleanup()

    def call(self, operation="op", level="化神境", pair="2026-08-12 12:00:00"):
        return self.service.apply(operation, "m", "a", occurred_at="2026-07-13 12:00:00",
            expected_apprentice_level=level, graduation_eligible=False,
            apprentice_cd_until="2026-07-27 12:00:00", pair_rebind_until=pair,
            history_limit=50, mentor_desc="徒弟离开", apprentice_desc="主动离师")


if __name__ == "__main__": unittest.main()
