import nonebot; nonebot.init()
import tempfile, unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetSkillReplaceService
from tests.test_db_backend import db_backend
class T(unittest.TestCase):


 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.d=Path(self.t.name)/'d'
  with db_backend.transaction(self.d) as c: c.execute("SELECT 1"); c.execute("INSERT INTO player_pet_item VALUES ('u','x','old',0)")
  self.s=PetSkillReplaceService(self.d)
 def tearDown(self): self.t.cleanup()
