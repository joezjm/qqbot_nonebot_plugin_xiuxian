from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import SectMembershipService
from tests.test_db_backend import db_backend


class SectDonationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "sect.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s)", ("user", 1, 1000, 20))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s, %s)", (1, 50, 100, 200))
            conn.execute("INSERT INTO sects VALUES (%s, %s, %s, %s)", (2, 0, 0, 0))
        self.service = SectMembershipService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.database) as conn:
            user = conn.execute("SELECT sect_id, stone, sect_contribution FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()
            sect = conn.execute("SELECT sect_used_stone, sect_scale, sect_materials FROM sects WHERE sect_id=%s", (1,)).fetchone()
            table = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("sect_donation_operations",),
            ).fetchone()
            operations = conn.execute("SELECT COUNT(*) FROM sect_donation_operations").fetchone()[0] if table else 0
        return tuple(map(int, user)), tuple(map(int, sect)), int(operations)


if __name__ == "__main__":
    unittest.main()
