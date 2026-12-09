from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.migrations import apply_trade_xianshi_purchase
from nonebot_plugin_xiuxian_2.features.trade.xianshi_purchase_repository import (
    XianshiPurchaseSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import result_failure


class XianshiPurchaseWriteRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_platform_schema(uow)
            apply_trade_xianshi_purchase(uow)
            uow.execute(
                "SELECT 1"

            )
            uow.execute(
                "SELECT 1"


            )
            uow.executemany(
                "INSERT INTO user_xiuxian(user_id,stone,user_stamina) VALUES(?,?,?)",
                (("buyer", 1000, 20), ("seller", 100, 20)),
            )
            uow.execute(
                "INSERT INTO xianshi_item(id,user_id,goods_id,name,type,price,quantity) "
                "VALUES('listing-1','seller',1001,'法器','装备',200,2)"
            )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _execute(self, sql: str) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(sql)

    def _rows(self, sql: str):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_all(sql)

    def _purchase(self, *, operation_id="purchase-1", quantity=1, stamina=True):
        return XianshiPurchaseSqlRepository(self.database).purchase(
            operation_id,
            "buyer",
            "listing-1",
            quantity,
            max_goods_num=99,
            stamina_operation_id="batch-1" if stamina else None,
            stamina_cost=10 if stamina else 0,
        )

    def _assert_zero_write(self) -> None:
        self.assertEqual(
            [(row["user_id"], row["stone"], row["user_stamina"]) for row in self._rows(
                "SELECT user_id,stone,user_stamina FROM user_xiuxian ORDER BY user_id"
            )],
            [("buyer", 1000, 20), ("seller", 100, 20)],
        )
        self.assertEqual(
            self._rows("SELECT id,quantity FROM xianshi_item"),
            [{"id": "listing-1", "quantity": 2}],
        )
        self.assertEqual(self._rows("SELECT * FROM back"), [])
        self.assertEqual(self._rows("SELECT * FROM xianshi_operations"), [])
        self.assertEqual(self._rows("SELECT * FROM xianshi_stamina_operations"), [])


if __name__ == "__main__":
    unittest.main()
