import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import ActivityPointShopPurchaseService
from tests.test_db_backend import db_backend


class ActivityPointShopPurchaseTests(unittest.TestCase):
    def test_activity_service_defers_point_shop_service_construction(self):
        from nonebot_plugin_xiuxian_2.features.activity import service

        self.assertIsNone(service._point_shop_purchase_service_instance)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name)
        self.activity, self.game = root / "activity.db", root / "game.db"
        with db_backend.transaction(self.activity) as conn:
            conn.execute("INSERT INTO activity_point_balance(activity_key,user_id,points,update_time) VALUES('a','u',1000,'')")
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('u',10)")
        self.service = ActivityPointShopPurchaseService(self.activity, self.game)
        self.rewards = [{"type": "stone", "quantity": 50}, {"id": 101, "name": "活动令", "type": "道具", "quantity": 2}]

    def tearDown(self): self.tmp.cleanup()

    def purchase(self, operation="op", *, service=None, **changes):
        args = dict(operation_id=operation,user_id="u",activity_key="a",item_key="i",quantity=2,unit_cost=100,
                    personal_limit=3,stock_limit=4,rewards=self.rewards,max_goods_num=100)
        args.update(changes); return (service or self.service).purchase(**args)


if __name__ == "__main__": unittest.main()
