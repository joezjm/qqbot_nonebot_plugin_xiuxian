from __future__ import annotations
import json, tempfile, unittest
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import DemonClaimService
from nonebot_plugin_xiuxian_2.compatibility.legacy_demon_claim import (
    DemonClaimResult as CompatibilityDemonClaimResult,
    DemonClaimService as CompatibilityDemonClaimService,
)
from tests.test_db_backend import db_backend

class DemonClaimServiceTests(unittest.TestCase):


    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name); self.g=root/'g.db'; self.p=root/'p.db'; self.claimed={}
        with db_backend.transaction(self.g) as c:
            c.execute("SELECT 1"); c.execute('INSERT INTO user_xiuxian VALUES (%s,%s,%s)',('u',10,20)); c.execute("SELECT 1")
        with db_backend.transaction(self.p) as c:
            c.execute("SELECT 1"); c.execute('INSERT INTO world_event_state VALUES (%s,%s,%s)',('global','e1','{}'))
        self.s=DemonClaimService(self.g,self.p); self.items=[{'id':1,'name':'i','type':'t','amount':2}]
    def tearDown(self): self.tmp.cleanup()
    def claim(self,op='c',**kw): return self.s.claim(op,'global',kw.get('event','e1'),'u',kw.get('claimed',{}),kw.get('stone',5),kw.get('exp',6),kw.get('items',self.items),kw.get('max',99))
    def state(self):
        with db_backend.connection(self.g) as c: u=c.execute('SELECT stone,exp FROM user_xiuxian').fetchone(); i=c.execute('SELECT goods_num FROM back').fetchone()
        with db_backend.connection(self.p) as c: cl=json.loads(c.execute('SELECT claimed FROM world_event_state').fetchone()[0])
        return tuple(map(int,u)), int(i[0]) if i else 0, cl

