from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import TeamStateSnapshot
from tests import test_dungeon_team_leave_writes as fixtures


class DungeonTeamKickWriteTests(unittest.TestCase):
    prepare = fixtures.DungeonTeamLeaveWriteTests.prepare
    state = staticmethod(fixtures.DungeonTeamLeaveWriteTests.state)


    pass


if __name__ == "__main__":
    unittest.main()
