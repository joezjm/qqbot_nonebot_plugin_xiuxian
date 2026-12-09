import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.dungeon.repository import DungeonSessionSqlRepository
from tests.test_db_backend import db_backend


class DungeonExploreReplayRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.game=Path(self.temp.name)/'g.db';self.player=Path(self.temp.name)/'p.db'
        with db_backend.transaction(self.game) as c:
            c.execute("SELECT 1")
        self.repo=DungeonSessionSqlRepository(self.game,self.player)
    def tearDown(self):self.temp.cleanup()


if __name__=='__main__':unittest.main()
