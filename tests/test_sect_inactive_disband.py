from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.transaction_service import (
    SectDisbandService,
)
from tests.test_db_backend import db_backend


class SectInactiveDisbandTests(unittest.TestCase):
    checked_at = "2026-07-14 12:05:20"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "sect.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"
            )
        self.service = SectDisbandService(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def add_sect(self, sect_id, name, owner, closed, members=()):
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO sects VALUES(%s,%s,%s,%s)",
                (sect_id, name, owner, int(closed)),
            )
            for user_id, position, last_active in members:
                conn.execute(
                    "INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,100)",
                    (user_id, user_id, sect_id, position),
                )
                if last_active is not None:
                    conn.execute(
                        "INSERT INTO user_cd VALUES(%s,%s)",
                        (user_id, last_active),
                    )

    def disband(
        self,
        operation,
        sect_id,
        reason,
        name,
        owner,
        closed,
        members,
        active=(),
        **kwargs,
    ):
        return self.service.disband_inactive(
            operation,
            sect_id,
            reason,
            expected_sect_name=name,
            expected_owner_id=owner,
            expected_closed=closed,
            expected_member_ids=members,
            expected_active_candidate_ids=active,
            checked_at=kwargs.get("checked_at", self.checked_at),
            inactivity_days=30,
        )

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return None if row is None else row[0]


    def test_automatic_entry_uses_stable_transactional_services(self):
        source = (
            (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/sect/presentation/sect_commands.py'
        ).read_text(encoding="utf-8")
        handler = source.split("async def auto_handle_inactive_sect_owners", 1)[1].split(
            "@sect_help.handle", 1
        )[0]
        self.assertEqual(handler.count("sect_application.disband_inactive("), 3)
        self.assertNotIn("sql_message.delete_sect(", handler)
        self.assertNotIn("time.time_ns()", handler)
        self.assertIn("maintenance_key", handler)


if __name__ == "__main__":
    unittest.main()
