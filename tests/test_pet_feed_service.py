import nonebot; nonebot.init()
import tempfile, unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetFeedService
from tests.test_db_backend import db_backend
class T(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); r=Path(self.t.name); self.g=r/'g'; self.p=r/'p'
  with db_backend.transaction(self.g) as c: c.execute("SELECT 1"); c.execute("INSERT INTO back VALUES ('u',7,3)")
  with db_backend.transaction(self.p) as c: c.execute("SELECT 1"); c.execute("INSERT INTO player_pet_item VALUES ('u','x',1,0,0,1,0)")
  self.s=PetFeedService(self.g,self.p)
 def tearDown(self): self.t.cleanup()
