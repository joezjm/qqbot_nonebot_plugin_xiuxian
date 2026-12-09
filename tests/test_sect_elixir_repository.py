import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend
class SectElixirRepositoryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.db=Path(self.t.name)/'s.db'
  with db_backend.transaction(self.db) as c:
   c.execute("SELECT 1");c.execute("INSERT INTO user_xiuxian VALUES('u',1,1,100,0)");c.execute("SELECT 1");c.execute('INSERT INTO sects VALUES(1,1,100)');c.execute("SELECT 1");c.execute("SELECT 1")
  self.r=SectRenameSqlRepository(self.db)
 def tearDown(self):self.t.cleanup()
if __name__=='__main__':unittest.main()
