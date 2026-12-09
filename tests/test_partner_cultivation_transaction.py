import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerCultivationService
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerProtectionService
from nonebot_plugin_xiuxian_2.features.buff.relation_utils import safe_int
from nonebot_plugin_xiuxian_2.infrastructure.database.game_storage import number_count
from tests.test_db_backend import db_backend

class Tests(unittest.TestCase):

 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); r=Path(self.t.name); self.g=r/'g'; self.p=r/'p'
  with db_backend.transaction(self.g) as c:
   c.execute("SELECT 1"); c.executemany('INSERT INTO user_xiuxian VALUES (%s,%s,0,1,1,1,0)',[('a',1000),('b',2000)])
  with db_backend.transaction(self.p) as c:
   c.execute("SELECT 1"); c.executemany('INSERT INTO partner VALUES (%s,%s,%s)',[('a','b',3),('b','a',4)])
   c.execute("SELECT 1"); c.executemany('INSERT INTO partner_two_exp_usage VALUES(%s,0)', [('a',),('b',)])
   PartnerProtectionService.ensure_schema(c)
  self.s=PartnerCultivationService(self.g,self.p)
 def tearDown(self): self.t.cleanup()
 def call(self,op='x',gain=100,aff=3,protection=None,power_1=1,power_2=2,hp_1=3,mp_1=4,atk_1=5,hp_2=6,mp_2=7,atk_2=8,expected_exp_1=1000,expected_exp_2=2000): return self.s.apply(op,'a','b',expected_exp_1=expected_exp_1,expected_exp_2=expected_exp_2,exp_1=gain,exp_2=200,used_count=2,power_1=power_1,power_2=power_2,hp_1=hp_1,mp_1=mp_1,atk_1=atk_1,hp_2=hp_2,mp_2=mp_2,atk_2=atk_2,expected_affection_1=aff,expected_affection_2=4,affection_1=40,affection_2=20,expected_target_protection=protection)
