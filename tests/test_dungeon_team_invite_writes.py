from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication


class DungeonTeamInviteWriteTests(unittest.TestCase):
    def prepare(self, directory):
        game, player = Path(directory) / "game.db", Path(directory) / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER fail_invite")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?)", [("leader",), ("member",)])
        with DatabaseUnitOfWork(player) as uow:
            migrations.apply_dungeon_team_schema(uow)
            migrations.apply_dungeon_team_members_index(uow)
            migrations.apply_dungeon_team_invite_expiry(uow)
            uow.execute("DROP TRIGGER fail_invite")
        app = DungeonTeamApplication(player, game_database=game)
        self.assertEqual(app.create("create", "team", "Trial", "leader", "g", "now", 1).status, "applied")
        with DatabaseUnitOfWork(player) as uow:
            uow.executemany(
                "INSERT INTO dungeon_team_invites(invite_id,team_id,inviter_id,invitee_id,group_id,created_at,expires_at,bot_id,source_message_id,notification_scene) VALUES(?,?,?,?,?,?,?,?,?,?)",
                [("old-1", "old-team", "old-leader", "member", "old-g", 40, 100, "old-bot", "old-message", "group"),
                 ("old-2", "old-team", "old-leader", "member", "old-g", 20, 80, "old-bot", "old-message-2", "group")],
            )
        return app

    @staticmethod
    def invite(app, *, operation="invite", target="member", now=100):
        return app.invite(operation, "new-invite", "team", "leader", target, "g", now + 60, now,
                          bot_id="bot", source_message_id="message", notification_scene="group")

    @staticmethod
    def state(app):
        with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
            return {table: uow.query_all(f"SELECT * FROM {table} ORDER BY rowid")
                    for table in ("teams", "dungeon_team_members", "dungeon_team_invites", "dungeon_team_operations", "team_cd")}


if __name__ == "__main__":
    unittest.main()
