from tests import mysql_client
import tempfile, unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.dungeon.repository import DungeonSessionSqlRepository
from tests.test_db_backend import db_backend


class DungeonSessionRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.db=Path(self.t.name)/'p.db'
        with db_backend.transaction(self.db) as c:
            c.execute("SELECT 1");c.execute("INSERT INTO player_dungeon_status VALUES('u','d1','not_started',2,5,'2026-09-15',3,'r3')");c.execute("SELECT 1")
        self.r=DungeonSessionSqlRepository(self.db,self.db);self.expected={'dungeon_id':'d1','dungeon_status':'not_started','current_layer':2,'total_layers':5,'last_reset_date':'2026-09-15','reset_generation':3,'reset_operation_id':'r3'};self.dungeon={'dungeon_id':'d1','date':'2026-09-15'}
    def tearDown(self):self.t.cleanup()


if __name__=='__main__':unittest.main()
