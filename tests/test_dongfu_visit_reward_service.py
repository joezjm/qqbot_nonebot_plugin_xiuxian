from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import DongfuVisitRewardService
from tests.test_db_backend import db_backend

class DongfuVisitRewardServiceTests(unittest.TestCase):

 def setUp(self):
  self.temp_dir=tempfile.TemporaryDirectory(); root=Path(self.temp_dir.name); self.game,self.player=root/"game.sqlite3",root/"player.sqlite3"
  with db_backend.transaction(self.game) as c: c.execute("SELECT 1"); c.execute("INSERT INTO user_xiuxian VALUES (%s,%s)",("u",100))
  with db_backend.transaction(self.player) as c: c.execute("SELECT 1"); c.execute("INSERT INTO dongfu_status VALUES (%s,%s)",("u",1)); c.execute("INSERT INTO dongfu_status VALUES (%s,%s)",("t",1))
  self.service=DongfuVisitRewardService(self.game,self.player)
 def tearDown(self): self.temp_dir.cleanup()
 def reward(self,op="op",**kw):
  v=dict(target="t",gain=200); v.update(kw); return self.service.reward(op,"u",v["target"],v["gain"])
 def stone(self):
  with db_backend.connection(self.game) as c: return int(c.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s",("u",)).fetchone()[0])
