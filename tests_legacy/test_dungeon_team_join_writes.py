from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication


class DungeonTeamJoinWriteTests(unittest.TestCase):
    def prepare(self, directory, *, existing_cooldown=False):
        game, player = Path(directory) / "game.db", Path(directory) / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER fail_join")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?)", [("leader",), ("member",)])
        with DatabaseUnitOfWork(player) as uow:
            migrations.apply_dungeon_team_schema(uow)
            migrations.apply_dungeon_team_members_index(uow)
            migrations.apply_dungeon_team_invite_expiry(uow)
            uow.execute("DROP TRIGGER fail_join")
            if existing_cooldown:
                uow.execute("INSERT INTO team_cd VALUES('member','original-cooldown',0)")
        app = DungeonTeamApplication(player, game_database=game)
        self.assertEqual(app.create("create", "team", "Trial", "leader", "g", "now", 1).status, "applied")
        self.assertEqual(app.invite("send", "invite", "team", "leader", "member", "g", 160, 100,
                                    bot_id="bot", source_message_id="message", notification_scene="group").status, "applied")
        return app

    @staticmethod
    def join(app, *, operation="join", invite="invite", group="g", now=101):
        return app.join(operation, invite, "team", "leader", "member", group, now)

    @staticmethod
    def state(app):
        with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
            return {table: uow.query_all(f"SELECT * FROM {table} ORDER BY rowid")
                    for table in ("teams", "dungeon_team_members", "dungeon_team_invites", "team_cd", "dungeon_team_operations")}


    def test_exact_deadline_and_subject_failures_leave_invite_and_members_untouched(self):
        for kwargs, reason in (({"now": 160}, "team_invite_expired"), ({"invite": "missing"}, "team_invite_missing"),
                               ({"group": "wrong"}, "invite_subject_mismatch")):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as directory:
                app = self.prepare(directory)
                before = self.state(app)
                rejected = self.join(app, **kwargs)
                self.assertEqual((rejected.status, rejected.reason), ("invite_invalid", reason))
                after = self.state(app)
                for table in before.keys() - {"dungeon_team_operations"}:
                    self.assertEqual(after[table], before[table])
                self.assertEqual(json.loads(after["dungeon_team_operations"][-1]["result_json"])["reason"], reason)
                self.assertEqual(self.join(app, **kwargs), rejected)
                self.assertEqual(self.join(app, operation="corrected", now=159.999).status, "applied")


if __name__ == "__main__":
    unittest.main()
