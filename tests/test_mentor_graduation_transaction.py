import json,tempfile,unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import MentorGraduationService
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import failure_reply
class Tests(unittest.TestCase):

 def setUp(self):
  self.t=tempfile.TemporaryDirectory();r=Path(self.t.name);self.g=r/'g';self.p=r/'p'
  with db_backend.transaction(self.g) as c:c.execute("SELECT 1");c.executemany('INSERT INTO user_xiuxian VALUES (%s,%s)',[('m',10),('a',20)])
  with db_backend.transaction(self.p) as c:c.execute("SELECT 1");c.executemany('INSERT INTO mentor VALUES (%s,%s,%s,%s,%s,%s,%s)',[('m',None,json.dumps(['a']),'{}','[]',None,0),('a','m','[]','{}','[]','now',2)])
  self.s=MentorGraduationService(self.g,self.p)
 def tearDown(self):self.t.cleanup()
 def call(self,op='x',ar=5):return self.s.apply(op,'m','a',expected_mentor_stone=10,expected_apprentice_stone=20,apprentice_reward=ar,mentor_reward=7,cooldown_days=7,history_limit=50,mentor_desc='graduate',apprentice_desc='graduate',apprentice_title_ids=['1'],mentor_title_ids=['2'])
