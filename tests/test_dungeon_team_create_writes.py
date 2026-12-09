from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_team_members_index, apply_dungeon_team_schema
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication


class DungeonTeamCreateWriteTests(unittest.TestCase):
    def prepare(self, directory):
        game, player = Path(directory) / "game.db", Path(directory) / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER fail_create")
            uow.execute("INSERT INTO user_xiuxian VALUES('leader')")
        with DatabaseUnitOfWork(player) as uow:
            apply_dungeon_team_schema(uow)
            apply_dungeon_team_members_index(uow)
            uow.execute("DROP TRIGGER fail_create")
            uow.execute("INSERT INTO player_dungeon_status VALUES('leader','not_started')")
        return DungeonTeamApplication(player, game_database=game)

    @staticmethod
    def create(application, *, name="Trial"):
        return application.create("create", "team", name, "leader", "g", "now", 100)

    @staticmethod
    def state(application):
        with DatabaseUnitOfWork(application.repository.database, read_only=True) as uow:
            return {
                table: uow.query_all(f"SELECT * FROM {table} ORDER BY rowid")
                for table in ("teams", "dungeon_team_members", "dungeon_team_operations", "team_cd")
            }


if __name__ == "__main__":
    unittest.main()
