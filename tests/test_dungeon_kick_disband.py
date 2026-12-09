from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import (
    DungeonTeamExitService,
)
from tests.test_db_backend import db_backend


class DungeonKickDisbandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO teams VALUES (%s, %s, %s, %s, %s)",
                (
                    "team-1",
                    "team-1",
                    "trial",
                    "leader",
                    json.dumps(["leader", "member", "newcomer"]),
                ),
            )
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO team_cd VALUES (%s, %s, %s)",
                [("leader", "", 1), ("member", "", 1), ("newcomer", "", 0)],
            )
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO player_dungeon_status VALUES (%s, %s)",
                [("leader", "not_started"), ("member", "not_started"), ("newcomer", "not_started")],
            )
            conn.execute(
                "SELECT 1"


            )
            conn.executemany(
                "INSERT INTO dungeon_team_invites VALUES (%s, %s, %s, %s, %s, %s, NULL)",
                [
                    ("invite-team", "team-1", "leader", "waiting", "100", 9999999999),
                    ("invite-member", "other", "other", "member", "100", 9999999999),
                ],
            )
        self.service = DungeonTeamExitService(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self, sql: str, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()

    def snapshot(self):
        snapshot = self.service.snapshot("team-1")
        self.assertIsNotNone(snapshot)
        return snapshot


if __name__ == "__main__":
    unittest.main()
