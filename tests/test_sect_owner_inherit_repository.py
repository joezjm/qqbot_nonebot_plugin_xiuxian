import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.owner_inherit_repository import SectOwnerInheritSqlRepository
from tests.test_db_backend import db_backend
from tests.sect_fixtures import migrate_sect

class SectOwnerInheritRepositoryTests(unittest.TestCase):
    def _database(self, temp):
        db = Path(temp) / 'sect.db'
        migrate_sect(db)
        with db_backend.transaction(db) as c:
            c.execute("SELECT 1")
            c.execute("INSERT INTO user_xiuxian VALUES('candidate',1,2,'候选人',10)")
            c.execute("SELECT 1")
            c.execute("INSERT INTO sects VALUES(1,NULL,'青云',1,0)")
        return db


