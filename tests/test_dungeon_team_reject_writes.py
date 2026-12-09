from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon import migrations
from nonebot_plugin_xiuxian_2.features.dungeon.team_application import DungeonTeamApplication


class DungeonTeamRejectWriteTests(unittest.TestCase):
    def prepare(self, directory, *, routing=True):
        game, player = Path(directory) / "game.db", Path(directory) / "player.db"
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER fail_reject")
            uow.executemany("INSERT INTO user_xiuxian VALUES(?)", [("leader",), ("member",)])
        with DatabaseUnitOfWork(player) as uow:
            migrations.apply_dungeon_team_schema(uow)
            migrations.apply_dungeon_team_members_index(uow)
            if routing:
                migrations.apply_dungeon_team_invite_expiry(uow)
            uow.execute("DROP TRIGGER fail_reject")
        app = DungeonTeamApplication(player, game_database=game)
        self.assertEqual(app.create("create", "team", "Trial", "leader", "g", "now", 1).status, "applied")
        route = dict(bot_id="bot", source_message_id="message", notification_scene="group") if routing else {}
        self.assertEqual(app.invite("send", "invite", "team", "leader", "member", "g", 160, 100, **route).status, "applied")
        return app

    @staticmethod
    def reject(app, *, operation="reject", invite="invite", user="member", group="g", now=101):
        return app.reject(operation, invite, user, group, now)

    @staticmethod
    def state(app):
        with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
            return {table: uow.query_all(f"SELECT * FROM {table} ORDER BY rowid")
                    for table in ("teams", "dungeon_team_members", "dungeon_team_invites", "team_cd", "dungeon_team_operations")}


    def test_known_subject_failures_retain_reason_in_receipt_and_replay(self):
        for kwargs, reason in (({"invite": "missing"}, "team_invite_missing"), ({"user": "other"}, "invite_subject_mismatch")):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as directory:
                app = self.prepare(directory)
                before = self.state(app)
                rejected = self.reject(app, **kwargs)
                self.assertEqual((rejected.status, rejected.reason, rejected.subject), ("invite_invalid", reason, kwargs.get("invite", "invite")))
                after = self.state(app)
                for table in before.keys() - {"dungeon_team_operations"}:
                    self.assertEqual(before[table], after[table])
                self.assertEqual(json.loads(after["dungeon_team_operations"][-1]["result_json"])["reason"], reason)
                self.assertEqual(self.reject(app, **kwargs), rejected)

    def test_original_late_pending_and_legacy_schema_replay_contracts_remain(self):
        for routing in (False, True):
            with self.subTest(routing=routing), tempfile.TemporaryDirectory() as directory:
                app = self.prepare(directory, routing=routing)
                wrong_group = self.reject(app, operation="wrong", group="other")
                self.assertEqual((wrong_group.status, wrong_group.group_id), ("wrong_group", "g"))
                self.assertEqual(self.reject(app, now=999).status, "applied")
                resolved = self.reject(app, operation="resolved")
                self.assertEqual((resolved.status, resolved.reason), ("invite_invalid", "team_invite_resolved"))
                committed = self.state(app)
                with DatabaseUnitOfWork(app.repository.database) as uow:
                    uow.execute("DROP TRIGGER fail_reject")
                replay = self.reject(app)
                self.assertEqual(replay.status, "applied")
                with DatabaseUnitOfWork(app.repository.database, read_only=True) as uow:
                    self.assertEqual(uow.query_all("SELECT * FROM dungeon_team_operations ORDER BY rowid"), committed["dungeon_team_operations"])


if __name__ == "__main__":
    unittest.main()
