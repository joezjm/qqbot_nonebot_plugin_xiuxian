import json, tempfile, unittest
from pathlib import Path
import nonebot

nonebot.init()
from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetTravelStartService
from tests.test_db_backend import db_backend

class T(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.db=Path(self.t.name)/'p'
  with db_backend.transaction(self.db) as c:
   c.execute("SELECT 1"); c.execute("INSERT INTO player_pet VALUES('u',NULL)")
   c.execute("SELECT 1"); c.execute("INSERT INTO player_pet_item VALUES('u','p',1)")
  self.s=PetTravelStartService(self.db); self.travel={'pet_uid':'p','start_at':1}
 def tearDown(self): self.t.cleanup()
