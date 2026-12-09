from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication
from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import TeamStateSnapshot


class DungeonTeamTransferWriteTests(unittest.TestCase):
    @staticmethod
    def prepare(directory):
        game, player = Path(directory) / "game.db", Path(directory) / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER fail_transfer")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?)", [("leader",), ("member",), ("other",)])
        with DatabaseUnitOfWork(player) as uow:
            migrations.apply_dungeon_team_schema(uow)
            migrations.apply_dungeon_team_members_index(uow)
            uow.execute("DROP TRIGGER fail_transfer")
        app = DungeonTeamApplication(player, game_database=game)
        app.create("create", "team", "Trial", "leader", "g", "now", 1)
        app.invite("invite-op", "invite", "team", "leader", "member", "g", 160, 100)
        joined = app.join("join", "invite", "team", "leader", "member", "g", 101)
        if joined.status != "applied":
            raise AssertionError(joined)
        return app

    @staticmethod
    def state(app):
        with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
            return {table: uow.query_all(f"SELECT * FROM {table} ORDER BY rowid")
                    for table in ("teams", "dungeon_team_members", "team_cd", "dungeon_team_operations")}


if __name__ == "__main__":
    unittest.main()
