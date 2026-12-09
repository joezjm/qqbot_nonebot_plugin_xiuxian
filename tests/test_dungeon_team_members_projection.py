from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_team_members_index, apply_dungeon_team_schema
from nonebot_plugin_xiuxian_2.features.dungeon.repository import DungeonSessionSqlRepository
from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import DungeonTeamRepository


class DungeonTeamMembersProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = Path(self.temp.name) / "player.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_dungeon_team_schema(uow)
            uow.execute("DROP TABLE dungeon_team_members")
            uow.execute("DROP TABLE dungeon_team_members")
            for user in ("leader", "member", "other", "last"):
                uow.execute("INSERT INTO user_xiuxian VALUES(?)", (user,))
                uow.execute("INSERT INTO player_dungeon_status VALUES(?,'not_started')", (user,))
            apply_dungeon_team_members_index(uow)
        self.repo = DungeonTeamRepository(self.database)

    def projection(self):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_all("SELECT team_id,member_id,version FROM dungeon_team_members ORDER BY team_id,member_id")

    def create(self):
        self.assertEqual(self.repo.create("create", "team", "Trial", "leader", "g", "now", 100).status, "applied")

    def join(self, user):
        self.assertEqual(self.repo.invite("invite-" + user, "i-" + user, "team", "leader", user, "g", 200, 100).status, "applied")
        self.assertEqual(self.repo.join("join-" + user, "i-" + user, "team", "leader", user, "g", 101).status, "applied")

    def assert_members(self, members, version):
        self.assertEqual(self.projection(), [
            {"team_id": "team", "member_id": member, "version": version}
            for member in sorted(set(members))
        ])
        for member in members:
            self.assertEqual(self.repo.team_id_for_user(member), "team")


