from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication
from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import TeamStateSnapshot


class DungeonTeamLeaveWriteTests(unittest.TestCase):
    def prepare(self, directory, *, joined=True, routing=True):
        game, player = Path(directory) / "game.db", Path(directory) / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER fail_leave")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?)", [("leader",), ("member",), ("other",)])
        with DatabaseUnitOfWork(player) as uow:
            migrations.apply_dungeon_team_schema(uow)
            migrations.apply_dungeon_team_members_index(uow)
            if routing:
                migrations.apply_dungeon_team_invite_expiry(uow)
            uow.execute("DROP TRIGGER fail_leave")
        app = DungeonTeamApplication(player, game_database=game)
        self.assertEqual(app.create("create", "team", "Trial", "leader", "g", "now", 1).status, "applied")
        route = dict(bot_id="bot", source_message_id="message", notification_scene="group") if routing else {}
        if joined:
            self.assertEqual(app.invite("send-member", "joined-invite", "team", "leader", "member", "g", 160, 100, **route).status, "applied")
            self.assertEqual(app.join("join", "joined-invite", "team", "leader", "member", "g", 101).status, "applied")
        self.assertEqual(app.invite("send-other", "pending-invite", "team", "leader", "other", "g", 180, 110, **route).status, "applied")
        return app

    @staticmethod
    def state(app):
        with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
            return {table: uow.query_all(f"SELECT * FROM {table} ORDER BY rowid")
                    for table in ("teams", "dungeon_team_members", "team_cd", "dungeon_team_invites",
                                  "dungeon_team_operations", "dungeon_team_exit_operations")}


if __name__ == "__main__":
    unittest.main()
