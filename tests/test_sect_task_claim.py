from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectMembershipService
from tests.test_db_backend import db_backend


class SectTaskClaimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", ("user", 1, 0))
            conn.execute("INSERT INTO sects VALUES (%s)", (1,))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            task = conn.execute("SELECT task_key, task_data, status FROM sect_task_state WHERE user_id=%s", ("user",)).fetchone()
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s", ("sect_task_claim_operations",)).fetchone()
            operations = conn.execute("SELECT COUNT(*) FROM sect_task_claim_operations").fetchone()[0] if exists else 0
        return tuple(task) if task else None, int(operations)


if __name__ == "__main__":
    unittest.main()
