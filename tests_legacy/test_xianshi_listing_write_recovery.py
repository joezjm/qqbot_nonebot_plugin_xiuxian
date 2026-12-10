from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.migrations import apply_trade_xianshi_listing
from nonebot_plugin_xiuxian_2.features.trade.xianshi_listing_repository import (
    XianshiListingSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class SequenceIds:
    def __init__(self) -> None:
        self.value = 0

    def new_id(self) -> str:
        self.value += 1
        return f"{self.value:032x}"


class XianshiListingWriteRecoveryTests(unittest.TestCase):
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
            uow.execute(
                "SELECT 1"


            )
            uow.execute("INSERT INTO user_xiuxian(user_id,stone,user_stamina) VALUES ('seller',1000000,100)")
            uow.execute("INSERT INTO back(user_id,goods_id,goods_num,bind_num,state,update_time,action_time) VALUES ('seller',1001,5,0,0,NULL,NULL)")
            apply_trade_xianshi_listing(uow)
        self.repository = XianshiListingSqlRepository(self.database, ids=SequenceIds())

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _rows(self, sql: str):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_all(sql)

    def _execute(self, sql: str) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(sql)

    def _list(self, operation_id: str = "listing-1", *, stamina_cost: int = 0):
        return self.repository.list_items(
            operation_id,
            "seller",
            1001,
            "法器",
            "装备",
            600000,
            2,
            stamina_cost=stamina_cost,
        )

    def _assert_zero_write(self) -> None:
        self.assertEqual(
            self._rows("SELECT user_id,stone,user_stamina FROM user_xiuxian"),
            [{"user_id": "seller", "stone": 1000000, "user_stamina": 100}],
        )
        self.assertEqual(
            self._rows("SELECT goods_num FROM back"),
            [{"goods_num": 5}],
        )
        self.assertEqual(self._rows("SELECT * FROM xianshi_item"), [])
        self.assertEqual(self._rows("SELECT * FROM xianshi_listing_operations"), [])


    def test_operation_conflict_keeps_specific_reason(self) -> None:
        self.assertEqual(self._list().status, "listed")
        conflict = self.repository.list_items(
            "listing-1", "seller", 1001, "法器", "装备", 700000, 2
        )
        self.assertEqual((conflict.status, conflict.reason, conflict.subject),
                         ("state_changed", "operation_conflict", "listing-1"))


if __name__ == "__main__":
    unittest.main()
