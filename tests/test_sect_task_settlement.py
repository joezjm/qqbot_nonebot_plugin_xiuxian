from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectMembershipService
from tests.test_db_backend import db_backend


class SectTaskSettlementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s, %s, %s)", ("user", 1, 1000, 500, 2000, 0, 20))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s, %s)", (1, 50, 100, 200))
            conn.execute("INSERT INTO sect_task_state VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", ("user", 1, "试炼", "{}", "2026-07-11", "accepted", 0, 1, "now", "now", None))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute("SELECT stone, hp, exp, sect_task, sect_contribution FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()
            sect = conn.execute("SELECT sect_used_stone, sect_scale, sect_materials FROM sects WHERE sect_id=1").fetchone()
            task = conn.execute("SELECT status, progress, completed_at FROM sect_task_state WHERE user_id=%s", ("user",)).fetchone()
            operations = conn.execute("SELECT COUNT(*) FROM sect_task_settlement_operations").fetchone()[0] if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s", ("sect_task_settlement_operations",)).fetchone() else 0
        return tuple(map(int, user)), tuple(map(int, sect)), (str(task[0]), int(task[1]), task[2] is not None), int(operations)


if __name__ == "__main__":
    unittest.main()
