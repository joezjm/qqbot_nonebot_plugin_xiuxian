from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_xianshi_listing,
    apply_trade_xianshi_plan_listing,
)
from nonebot_plugin_xiuxian_2.features.trade.xianshi_plan_listing_repository import (
    XianshiPlanListingSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class SequenceIds:
    def __init__(self) -> None:
        self.value = 0

    def new_id(self) -> str:
        self.value += 1
        return f"{self.value:032x}"


class XianshiPlanListingWriteRecoveryTests(unittest.TestCase):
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
            uow.execute("INSERT INTO user_xiuxian(user_id,stone,user_stamina) VALUES ('seller',500000,100)")
            uow.executemany(
                "INSERT INTO back(user_id,goods_id,goods_num) VALUES(?,?,?)",
                (("seller", 1001, 3), ("seller", 1002, 2)),
            )
            apply_trade_xianshi_listing(uow)
            apply_trade_xianshi_plan_listing(uow)
        self.repository = XianshiPlanListingSqlRepository(self.database, ids=SequenceIds())
        self.plan = [
            {"goods_id": 1001, "name": "法器", "goods_type": "装备", "price": 600000, "quantity": 2},
            {"goods_id": 1002, "name": "灵草", "goods_type": "药材", "price": 800000, "quantity": 1},
        ]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _execute(self, sql: str) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(sql)

    def _rows(self, sql: str):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_all(sql)

    def _list(self, operation_id: str = "plan-1"):
        return self.repository.list_plan(operation_id, "seller", self.plan, stamina_cost=30)

    def _assert_zero_write(self) -> None:
        self.assertEqual(
            self._rows("SELECT stone,user_stamina FROM user_xiuxian"),
            [{"stone": 500000, "user_stamina": 100}],
        )
        self.assertEqual(
            self._rows("SELECT goods_id,goods_num FROM back ORDER BY goods_id"),
            [{"goods_id": 1001, "goods_num": 3}, {"goods_id": 1002, "goods_num": 2}],
        )
        self.assertEqual(self._rows("SELECT * FROM xianshi_item"), [])
        self.assertEqual(self._rows("SELECT * FROM xianshi_plan_listing_operations"), [])


    def test_operation_conflict_keeps_specific_reason(self) -> None:
        self.assertEqual(self._list().status, "listed")
        changed = [dict(entry) for entry in self.plan]
        changed[0]["price"] += 1
        conflict = self.repository.list_plan("plan-1", "seller", changed, stamina_cost=30)
        self.assertEqual(
            (conflict.status, conflict.reason, conflict.subject),
            ("state_changed", "operation_conflict", "plan-1"),
        )


if __name__ == "__main__":
    unittest.main()
