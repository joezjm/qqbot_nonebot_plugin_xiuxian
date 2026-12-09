import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.close_mountain_repository import SectCloseMountainSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect

class SectCloseMountainRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / 'sect.db'
        migrate_sect(self.database)
        with db_backend.transaction(self.database) as conn:
            conn.execute("DELETE FROM sect_close_mountain_operations WHERE operation_id='recover'")
            conn.execute("INSERT INTO user_xiuxian VALUES('owner',1,0)")
            conn.execute("DELETE FROM sect_close_mountain_operations WHERE operation_id='recover'")
            conn.execute("INSERT INTO sects VALUES(1,'owner','青云',0,1)")
        self.repo = SectCloseMountainSqlRepository(self.database)
    def tearDown(self): self.temp.cleanup()


