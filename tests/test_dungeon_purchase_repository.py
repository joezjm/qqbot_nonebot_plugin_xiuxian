from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.dungeon.repository import DungeonPurchaseSqlRepository
from tests.test_db_backend import db_backend


class Clock:
    def now(self): return datetime(2026, 9, 15, 12)


class DungeonPurchaseRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.db=Path(self.temp.name)/'game.db'
        with db_backend.transaction(self.db) as c:
            c.execute("SELECT 1");c.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('u',100)")
            c.execute("SELECT 1")
            c.execute("SELECT 1")
        self.repo=DungeonPurchaseSqlRepository(self.db,self.db,clock=Clock())
    def tearDown(self):self.temp.cleanup()
    def buy(self,op='x',stone=100):return self.repo.purchase(op,'u',1,'item','type',2,10,stone,99,1)
    def test_success_and_replay(self):
        self.assertEqual('applied',self.buy()['status']);self.assertEqual('duplicate',self.buy()['status'])
        with db_backend.connection(self.db) as c:self.assertEqual((80,2),tuple(c.execute('SELECT stone,(SELECT goods_num FROM back) FROM user_xiuxian').fetchone()))
    def test_stale_wallet_rejected(self):self.assertEqual('state_changed',self.buy('stale',99)['status'])


    def snapshot(self):
        with db_backend.connection(self.db) as conn:
            stone = conn.execute("SELECT stone FROM user_xiuxian WHERE user_id='u'").fetchall()
            inventory = conn.execute(
                "SELECT goods_name,goods_type,goods_num,bind_num FROM back WHERE user_id='u' AND goods_id=1"
            ).fetchall()
            receipt = conn.execute(
                "SELECT payload,result_status,quantity,cost,stone,inventory,response "
                "FROM dungeon_purchase_operations WHERE operation_id='x'"
            ).fetchall()
        return stone, inventory, receipt


if __name__=='__main__':unittest.main()
