from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.work.transaction_service import WorkClaimService
from tests.test_db_backend import db_backend


class WorkClaimServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s)", ("u", 3))
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_cd VALUES(%s,%s,%s,%s)", ("u", 0, "0", None))
        self.service = WorkClaimService(self.database)
        self.offer = {
            "tasks": {"采药": {"time": 5}, "镇妖": {"time": 8}},
            "status": 1,
            "refresh_time": "2026-07-13 10:00:00",
            "user_level": "筑基",
        }

    def tearDown(self):
        self.temp.cleanup()

    def claim(self, operation="claim", **changes):
        values = {"count": 3, "offer": self.offer, "index": 2, "started": "2026-07-13 10:05:00"}
        values.update(changes)
        return self.service.claim(
            operation, "u", values["count"], values["offer"], values["index"], values["started"]
        )

    def state(self):
        with db_backend.connection(self.database) as conn:
            count = conn.execute("SELECT work_num FROM user_xiuxian WHERE user_id=%s", ("u",)).fetchone()[0]
            work = conn.execute(
                "SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id=%s", ("u",)
            ).fetchone()
            try:
                snapshot = conn.execute(
                    "SELECT snapshot FROM work_active_snapshots WHERE user_id=%s", ("u",)
                ).fetchone()
            except db_backend.OperationalError:
                snapshot = None
        return int(count), tuple(work), snapshot


if __name__ == "__main__":
    unittest.main()
