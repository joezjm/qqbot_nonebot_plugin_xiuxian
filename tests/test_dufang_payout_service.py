from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.dufang.transaction_service import DufangBetService, DufangPayoutService
from tests.test_db_backend import db_backend

class DufangPayoutServiceTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name);self.game=root/'g.db';self.player=root/'p.db'
  with db_backend.transaction(self.game) as c:c.execute("SELECT 1");c.execute('INSERT INTO user_xiuxian VALUES (%s,%s)',('u',1000))
  self.bet=DufangBetService(self.game,self.player);self.pay=DufangPayoutService(self.game,self.player);self.bet.place('bet','u',300,'start')
 def tearDown(self):self.temp.cleanup()
 def state(self):
  with db_backend.connection(self.game) as c:return int(c.execute('SELECT stone FROM user_xiuxian').fetchone()[0]),str(c.execute('SELECT status FROM dufang_bets').fetchone()[0])
