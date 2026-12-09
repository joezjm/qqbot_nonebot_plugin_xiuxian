import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import MentorTransmissionService
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import failure_reply

class Tests(unittest.TestCase):

 def setUp(self):
  self.t=tempfile.TemporaryDirectory();r=Path(self.t.name);self.g=r/'g';self.p=r/'p'
  with db_backend.transaction(self.g) as c:
   c.execute("SELECT 1");c.executemany('INSERT INTO user_xiuxian VALUES (%s,%s,0,1,1,1)',[('m',5000),('a',1000)])
  with db_backend.transaction(self.p) as c:
   c.execute("SELECT 1");c.executemany('INSERT INTO mentor VALUES (%s,%s,%s,%s)',[('m',None,json.dumps(['a']),'[]'),('a','m','[]','[]')])
  self.s=MentorTransmissionService(self.g,self.p)
 def tearDown(self):self.t.cleanup()
 def call(self,op='x',reward=100):return self.s.apply(op,'m','a',expected_apprentice_exp=1000,reward_exp=reward,power=9,hp=10,mp=11,atk=12,mentor_used=0,apprentice_used=0,daily_limit=3,history_limit=50,mentor_desc='give',apprentice_desc='receive')
