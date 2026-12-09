import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerBreakthroughService
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like

class Tests(unittest.TestCase):

 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); r=Path(self.t.name); self.g=r/'g'; self.p=r/'p'
  with db_backend.transaction(self.g) as c: c.execute("SELECT 1"); c.executemany('INSERT INTO user_xiuxian VALUES (%s,%s,0)',[('a',1000),('b',500)])
  with db_backend.transaction(self.p) as c: c.execute("SELECT 1"); c.executemany('INSERT INTO partner VALUES (%s,%s,%s)',[('a','b',100),('b','a',50)])
  self.s=PartnerBreakthroughService(self.g,self.p)
 def tearDown(self): self.t.cleanup()
 def call(self,op='x',reward=10): return self.s.apply(op,'a','b','筑基',expected_user_exp=1000,expected_partner_exp=500,expected_affection=100,reward_exp=reward,partner_power=99)

 def legacy(self,affection='1e2'):
  with db_backend.transaction(self.p) as c:
   c.execute('DROP TABLE partner')
   c.execute('DROP TABLE partner')
   c.executemany('INSERT INTO partner VALUES (%s,%s,%s)',[('a','b',affection),('b','a','5e1')])

 def snapshot(self):
  result=[]
  for database in (self.g,self.p):
   with db_backend.connection(database) as c:
    tables=c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
    result.append({row[0]:[tuple(item) for item in c.execute(f'SELECT * FROM "{row[0]}" ORDER BY rowid').fetchall()] for row in tables})
  return result


