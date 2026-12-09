import nonebot; nonebot.init()
import tempfile, unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.impart.transaction_service import ImpartDrawService
from nonebot_plugin_xiuxian_2.features.impart.card_bonus import BONUS_FIELDS
from tests.test_db_backend import db_backend
class T(unittest.TestCase):

 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); r=Path(self.t.name); self.g=r/'g'; self.i=r/'i'
  with db_backend.transaction(self.g) as c: c.execute("SELECT 1"); c.execute("INSERT INTO user_xiuxian VALUES ('u',100)")
  with db_backend.transaction(self.i) as c: c.execute("SELECT 1"); c.execute("INSERT INTO xiuxian_impart VALUES ('u',0,0)"); c.execute("SELECT 1")
  self.s=ImpartDrawService(self.g,self.i)
 def tearDown(self): self.t.cleanup()

