from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import DongfuArrayUpgradeService
from tests.test_db_backend import db_backend

class DongfuArrayUpgradeServiceTests(unittest.TestCase):


 def setUp(self):
  self.temp_dir=tempfile.TemporaryDirectory(); root=Path(self.temp_dir.name); self.game,self.player=root/"game.sqlite3",root/"player.sqlite3"
  with db_backend.transaction(self.game) as c:
   c.execute("SELECT 1"); c.execute("INSERT INTO user_xiuxian VALUES (%s,%s)",("u",1000)); c.execute("SELECT 1"); c.execute("INSERT INTO back VALUES (%s,%s,%s)",("u",21007,2))
  with db_backend.transaction(self.player) as c:
   c.execute("SELECT 1"); c.execute("INSERT INTO dongfu_status VALUES (%s,%s,%s)",("u",1,3))
  self.service=DongfuArrayUpgradeService(self.game,self.player)
 def tearDown(self): self.temp_dir.cleanup()
 def upgrade(self,op="op",**kw):
  v=dict(level=3,next=4,stone=500,item=21007,amount=1); v.update(kw); return self.service.upgrade(op,"u",v["level"],v["next"],v["stone"],v["item"],v["amount"])
 def state(self):
  with db_backend.connection(self.game) as c: u=c.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s",("u",)).fetchone(); i=c.execute("SELECT goods_num FROM back WHERE user_id=%s AND goods_id=%s",("u",21007)).fetchone()
  with db_backend.connection(self.player) as c: d=c.execute("SELECT array_level FROM dongfu_status WHERE user_id=%s",("u",)).fetchone()
  return int(u[0]),int(i[0]),int(d[0])
