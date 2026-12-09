from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.work.transaction_service import (
    WorkAbortCleanupService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_work_abort_cleanup import (
    WorkAbortCleanupService as LegacyWorkAbortCleanupService,
)
from tests.test_db_backend import db_backend


class WorkAbortCleanupTests(unittest.TestCase):


    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.db"
        self.offer = {"tasks": {"镇妖": {"time": 5}}, "status": 2, "refresh_time": "old"}
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute(
                "SELECT 1"
            )
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s)", ("u", 5_000_000))
            conn.execute("INSERT INTO user_cd VALUES(%s,%s,%s,%s)", ("u", 2, "start", "镇妖"))
            conn.execute("INSERT INTO work_offer_snapshots VALUES(%s,%s,%s)", ("u", json.dumps(self.offer), "old"))
            conn.execute("INSERT INTO work_active_snapshots VALUES(%s,%s,%s)", ("u", "{}", "start"))
        self.service = WorkAbortCleanupService(self.db)
        self.cd = {"type": 2, "create_time": "start", "scheduled_time": "镇妖"}

    def tearDown(self):
        self.temp.cleanup()

    def state(self):
        with db_backend.connection(self.db) as conn:
            stone = conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("u",)).fetchone()[0]
            cd = conn.execute("SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id=%s", ("u",)).fetchone()
            offers = conn.execute("SELECT COUNT(*) FROM work_offer_snapshots").fetchone()[0]
            active = conn.execute("SELECT COUNT(*) FROM work_active_snapshots").fetchone()[0]
        return int(stone), tuple(cd), int(offers), int(active)


if __name__ == "__main__":
    unittest.main()
