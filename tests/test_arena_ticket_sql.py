import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.arena.repository import ArenaChallengePurchaseSqlRepository
from tests.test_db_backend import db_backend
class ArenaTicketSqlTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();r=Path(self.t.name);self.g=r/'g';self.p=r/'p'
  with db_backend.transaction(self.g) as c:
   pass;c.execute("INSERT INTO back VALUES('u',9,3,3)");pass
  with db_backend.transaction(self.p) as c:pass;c.execute("INSERT INTO arena VALUES('u',2,1)")
  self.r=ArenaChallengePurchaseSqlRepository(self.g,self.p)
 def tearDown(self):self.t.cleanup()
if __name__=='__main__':unittest.main()