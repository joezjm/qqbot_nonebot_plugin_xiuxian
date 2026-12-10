from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.guishi_expired_repository import (
    GuishiExpiredOrderSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_expired_cleanup,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 24, 12, 34, 56, tzinfo=timezone.utc)


class GuishiExpiredRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.db"
        self.trade_database = root / "trade.db"
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute(
                "SELECT 1"


            )
        with DatabaseUnitOfWork(self.trade_database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,quantity,filled_quantity) VALUES('b1','seller',1001,'灵草','baitan',20,10,4)"
            )
            apply_trade_guishi_expired_cleanup(uow)
        self.repository = GuishiExpiredOrderSqlRepository(
            self.game_database, self.trade_database, clock=FixedClock()
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def inventory(self):
        with DatabaseUnitOfWork(self.game_database) as uow:
            row = uow.query_one(
                "SELECT goods_num,goods_type,update_time FROM back "
                "WHERE user_id='seller' AND goods_id=1001"
            )
            return None if row is None else (int(row["goods_num"]), row["goods_type"], row["update_time"])

    def order_exists(self, order_id: str = "b1") -> bool:
        with DatabaseUnitOfWork(self.trade_database) as uow:
            return uow.query_one("SELECT 1 AS present FROM guishi_item WHERE id=?", (order_id,)) is not None


    def test_full_inventory_and_owner_or_type_rejection_keep_order(self) -> None:
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute(
                "INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,create_time,update_time,bind_num) VALUES('seller',1001,'灵草','药材',5,NULL,NULL,0)"
            )
        full = self.repository.clear_baitan(
            operation_id="full-b1", order_id="b1", goods_type="药材", max_goods_num=10
        )
        self.assertEqual(full.status, "inventory_full")
        self.assertTrue(self.order_exists())

        owner = self.repository.clear_baitan(
            operation_id="owner-b1",
            order_id="b1",
            goods_type="药材",
            max_goods_num=10,
            expected_user_id="other",
        )
        self.assertEqual(owner.status, "not_owner")
        with DatabaseUnitOfWork(self.trade_database) as uow:
            uow.execute("UPDATE guishi_item SET item_type='qiugou' WHERE id='b1'")
        invalid = self.repository.clear_baitan(
            operation_id="invalid-b1", order_id="b1", goods_type="药材", max_goods_num=10
        )
        self.assertEqual(invalid.status, "not_baitan")


if __name__ == "__main__":
    unittest.main()
