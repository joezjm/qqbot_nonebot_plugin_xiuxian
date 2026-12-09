import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.trade_repository import TradeRepository
from tests.test_db_backend import db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.trade.migrations import apply_trade_xianshi_purchase


class TradeApplicationPurchaseTests(unittest.TestCase):
    def test_default_purchase_runs_from_startup_schema_without_legacy_initializer(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "game.db"
            with DatabaseUnitOfWork(database) as uow:
                uow.execute(
                    "SELECT 1"
                )
                uow.execute(
                    "SELECT 1"


                )
                apply_platform_schema(uow)
                apply_trade_xianshi_purchase(uow)
                uow.execute("INSERT INTO user_xiuxian(user_id,stone,user_stamina) VALUES('buyer',1000,20)")
                uow.execute("INSERT INTO user_xiuxian(user_id,stone,user_stamina) VALUES('seller',100,20)")
                uow.execute(
                    "INSERT INTO xianshi_item VALUES(?,?,?,?,?,?,?)",
                    ("listing-1", "seller", 1001, "法器", "装备", 200, 2),
                )

            app = TradeApplication(database, Path(temp) / "trade.db")
            result = app.purchase(
                operation_id="startup-purchase",
                user_id="buyer",
                listing_id="listing-1",
                quantity=1,
                max_goods_num=99,
            )
            replay = app.purchase(
                operation_id="startup-purchase",
                user_id="buyer",
                listing_id="listing-1",
                quantity=1,
                max_goods_num=99,
            )
            self.assertEqual((result.status, replay.status), ("applied", "replayed"))
    def test_default_purchase_uses_feature_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "trade.db"
            with db_backend.transaction(database) as conn:
                conn.execute("SELECT 1")
                conn.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('buyer',1000)")
                conn.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('seller',100)")
                conn.execute("SELECT 1")
            repository = TradeRepository(database, max_goods_num=99)
            with DatabaseUnitOfWork(database) as uow:
                apply_platform_schema(uow)
            repository.initialize()
            listing = repository.add_xianshi_item("seller", 1001, "法器", "装备", 200, 2)
            outcome = TradeApplication(database, database).purchase(
                operation_id="trade-feature-purchase", user_id="buyer", listing_id=listing, quantity=1, max_goods_num=99
            )
            replay = TradeApplication(database, database).purchase(
                operation_id="trade-feature-purchase", user_id="buyer", listing_id=listing, quantity=1, max_goods_num=99
            )
            self.assertEqual((outcome.status, replay.status), ("applied", "replayed"))
