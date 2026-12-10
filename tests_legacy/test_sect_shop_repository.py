import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from tests.test_db_backend import db_backend
class SectShopRepositoryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.db=Path(self.t.name)/'s.db'
  with db_backend.transaction(self.db) as c:
   c.execute("SELECT 1");c.execute("INSERT INTO user_xiuxian(user_id,sect_id,sect_contribution) VALUES('u',1,100)");c.execute("SELECT 1");c.execute('INSERT INTO sects(sect_id,sect_materials,closed) VALUES(1,100,0)');c.execute("SELECT 1");c.execute("SELECT 1");c.execute("SELECT 1")
  self.r=SectRenameSqlRepository(self.db)
 def tearDown(self):self.t.cleanup()
 def test_success_duplicate_and_limit(self):
  a=self.r.purchase('x','u',1,9,'item','type',2,10,5,0,99,week_key='2026-W38');b=self.r.purchase('x','u',1,9,'item','type',2,10,5,0,99,week_key='2026-W38');c=self.r.purchase('y','u',1,9,'item','type',4,10,5,2,99,week_key='2026-W38');self.assertEqual(('applied','duplicate','limit_reached'),(a['status'],b['status'],c['status']))
if __name__=='__main__':unittest.main()
