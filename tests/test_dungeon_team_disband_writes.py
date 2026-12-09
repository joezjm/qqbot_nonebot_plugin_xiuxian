from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from dataclasses import replace

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import TeamStateSnapshot
from tests import test_dungeon_team_leave_writes as fixtures


class DungeonTeamDisbandWriteTests(unittest.TestCase):
    state = staticmethod(fixtures.DungeonTeamLeaveWriteTests.state)

    def prepare(self, directory, *, routing=True):
        app = fixtures.DungeonTeamLeaveWriteTests.prepare(self, directory, routing=routing)
        with DatabaseUnitOfWork(app.repository.database) as uow:
            uow.execute("INSERT INTO team_cd(user_id,join_cd_until,had_first_join) VALUES('leader','original',1)")
        return app


if __name__ == "__main__":
    unittest.main()
