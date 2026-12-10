from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.trade.trade_repository import TradeRepository
from tests.test_db_backend import db_backend


class XianshiPlanListingBatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "xianshi-plan.sqlite3"
        with db_backend.transaction(self.database) as conn:
            TradeRepository.ensure_schema(conn)
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"


            )
        self.repository = TradeRepository(self.database, max_goods_num=99)
        self.repository.initialize()
        self.plan = [
            {"goods_id": 1001, "name": "测试法器", "goods_type": "装备", "price": 600000, "quantity": 2},
            {"goods_id": 1002, "name": "灵草", "goods_type": "药材", "price": 800000, "quantity": 1},
        ]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


    def test_duplicate_reuses_first_result_without_creating_more_rows(self) -> None:
        first = self.repository.add_xianshi_plan_items(
            "plan-repeat", "seller", self.plan, fee_charged=200000
        )
        second = self.repository.add_xianshi_plan_items(
            "plan-repeat", "seller", self.plan, fee_charged=500000
        )

        self.assertEqual((first.status, second.status), ("listed", "duplicate"))
        self.assertEqual((second.listed_quantity, second.fee_charged, second.fee_refund), (3, 200000, 0))
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_item"), 3)


    def seed_assets(self, *, stone=500000, first=3, second=2) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("seller", stone))
            conn.execute(
                "INSERT INTO back (user_id, goods_id, goods_name, goods_type, goods_num) "
                "VALUES (%s, %s, %s, %s, %s)",
                ("seller", 1001, "测试法器", "装备", first),
            )
            conn.execute(
                "INSERT INTO back (user_id, goods_id, goods_name, goods_type, goods_num) "
                "VALUES (%s, %s, %s, %s, %s)",
                ("seller", 1002, "灵草", "药材", second),
            )


if __name__ == "__main__":
    unittest.main()
