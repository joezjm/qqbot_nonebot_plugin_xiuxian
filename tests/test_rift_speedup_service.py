import tempfile,unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.rift.transaction_service import RiftSpeedupService
from tests.test_db_backend import db_backend
class T(unittest.TestCase):

 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.d=Path(self.t.name)/'d';
  with db_backend.transaction(self.d) as c:c.execute("SELECT 1");c.execute("INSERT INTO rift_entries VALUES ('u','active',20)");c.execute("SELECT 1");c.execute("INSERT INTO user_cd VALUES ('u',20)");c.execute("SELECT 1");c.execute("INSERT INTO back VALUES ('u',7,1)")
  self.s=RiftSpeedupService(self.d)
 def tearDown(self):self.t.cleanup()
