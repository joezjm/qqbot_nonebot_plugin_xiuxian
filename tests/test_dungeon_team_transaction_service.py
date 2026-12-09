from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import DungeonTeamTransactionService
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import (
    apply_dungeon_team,
    apply_dungeon_team_members_index,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class DungeonTeamTransactionServiceTests(unittest.TestCase):


    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s)", ("leader",))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s)", ("member",))
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_dungeon_status VALUES (%s,%s)", ("leader", "not_started"))
            conn.execute("INSERT INTO player_dungeon_status VALUES (%s,%s)", ("member", "not_started"))
        self.service = DungeonTeamTransactionService(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()

    def members(self, team_id="team-1"):
        with db_backend.connection(self.database) as conn:
            row = conn.execute("SELECT members FROM teams WHERE user_id=%s", (team_id,)).fetchone()
            return json.loads(row[0]) if row else []

    def create_team(self):
        return self.service.create("create-1", "team-1", "试炼队", "leader", "100", "2026-07-13 12:00:00")


if __name__ == "__main__":
    unittest.main()
