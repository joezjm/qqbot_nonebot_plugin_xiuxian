from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_xianshi_listing,
    apply_trade_xianshi_removal,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_removal_repository import (
    XianshiRemovalSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class XianshiRemovalWriteRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.execute(
                "SELECT 1"

            )
            apply_trade_xianshi_listing(uow)
            apply_trade_xianshi_removal(uow)
        self.repository = XianshiRemovalSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def reset(self) -> None:
        self.tearDown()
        self.setUp()

    def execute(self, sql: str) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(sql)

    def rows(self, sql: str):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_all(sql)

    def insert_listing(
        self,
        listing_id: str = "listing-1",
        seller_id: str = "seller",
        goods_id: int = 1001,
        name: str = "法器",
        goods_type: str = "装备",
        quantity: int = 2,
        price: int = 600000,
    ) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO xianshi_item VALUES(?,?,?,?,?,?,?)",
                (listing_id, seller_id, goods_id, name, goods_type, price, quantity),
            )

    def assert_zero_write(self) -> None:
        self.assertEqual(self.rows("SELECT * FROM xianshi_item"), [
            {
                "id": "listing-1", "user_id": "seller", "goods_id": 1001,
                "name": "法器", "type": "装备", "price": 600000, "quantity": 2,
            }
        ])
        self.assertEqual(self.rows("SELECT * FROM back"), [])
        self.assertEqual(self.rows("SELECT * FROM xianshi_removal_operations"), [])


if __name__ == "__main__":
    unittest.main()
