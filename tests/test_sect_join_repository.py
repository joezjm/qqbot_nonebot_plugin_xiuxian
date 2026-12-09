import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend
class SectJoinRepositoryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.db=Path(self.t.name)/'s.db'
  with db_backend.transaction(self.db) as c:
   c.execute("SELECT 1");c.execute("INSERT INTO user_xiuxian VALUES('new',NULL,NULL)");c.execute("SELECT 1");c.execute("INSERT INTO sects VALUES(1,'宗门',0,1,0)");c.execute("SELECT 1")
  self.r=SectRenameSqlRepository(self.db)
 def tearDown(self):self.t.cleanup()
 def row(self, sql):
  with db_backend.connection(self.db) as c:
   row=c.execute(sql).fetchone()
   return None if row is None else tuple(row)


if __name__=='__main__':unittest.main()
