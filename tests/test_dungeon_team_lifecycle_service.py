from __future__ import annotations

import json
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon.presentation.team_manager import (
    PersistentTeamInviteMapping,
)
from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import (
    DungeonTeamTransactionService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_dungeon_team_transactions import (
    DungeonTeamExitService as LegacyDungeonTeamExitService,
    DungeonTeamTransactionService as LegacyDungeonTeamTransactionService,
    TeamExitResult as LegacyTeamExitResult,
    TeamInviteSnapshot as LegacyTeamInviteSnapshot,
    TeamMutationResult as LegacyTeamMutationResult,
    TeamStateSnapshot as LegacyTeamStateSnapshot,
)
from tests.test_db_backend import db_backend


class DungeonTeamLifecycleServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES (%s)",
                ((user_id,) for user_id in ("leader", "member", "other", "waiting")),
            )
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO player_dungeon_status VALUES (%s,%s)",
                (
                    (user_id, "not_started")
                    for user_id in ("leader", "member", "other", "waiting")
                ),
            )
        self.service = DungeonTeamTransactionService(self.database)
        result = self.service.create(
            "create-1", "team-1", "trial", "leader", "100", "first-time"
        )
        self.assertEqual(result.status, "applied")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def row(self, sql: str, params=()):
        with db_backend.connection(self.database) as conn:
            return conn.execute(sql, params).fetchone()

    def members_and_version(self) -> tuple[list[str], int]:
        row = self.row(
            "SELECT members,version FROM teams WHERE user_id=%s", ("team-1",)
        )
        return json.loads(row[0]), int(row[1])

    def invite(
        self,
        operation_id: str,
        invite_id: str,
        user_id: str,
        *,
        expires_at: float = 200,
        now: float = 100,
    ):
        return self.service.invite(
            operation_id,
            invite_id,
            "team-1",
            "leader",
            user_id,
            "100",
            expires_at,
            now,
        )


class DungeonTeamLegacySchemaMigrationTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
