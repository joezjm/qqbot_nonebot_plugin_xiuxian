import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend
class SectKickRepositoryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.db=Path(self.t.name)/'s.db'
  with db_backend.transaction(self.db) as c:
   c.execute("SELECT 1");c.execute("INSERT INTO user_xiuxian VALUES('elder',1,2,0,'长老')");c.execute("INSERT INTO user_xiuxian VALUES('member',1,5,8,'成员')");c.execute("SELECT 1");c.execute("INSERT INTO sects VALUES(1,'宗门')");c.execute("SELECT 1")
  self.r=SectRenameSqlRepository(self.db)
 def tearDown(self):self.t.cleanup()
if __name__=='__main__':unittest.main()
