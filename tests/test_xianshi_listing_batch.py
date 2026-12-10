from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.trade.trade_repository import TradeRepository
from tests.test_db_backend import db_backend


class XianshiListingBatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "xianshi-listing.sqlite3"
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

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None

    def test_batch_listing_creates_all_rows_and_records_actual_fee(self) -> None:
        result = self.repository.add_xianshi_items(
            "listing-1", "seller", 1001, "测试法器", "装备", 600000, 3, fee_charged=180000
        )

        self.assertEqual(result.status, "listed")
        self.assertEqual((result.listed_quantity, result.fee_charged, result.fee_refund), (3, 180000, 0))
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_item"), 3)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_listing_operations"), 1)


    def test_invalid_quantity_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.repository.add_xianshi_items(
                "listing-invalid", "seller", 1001, "测试法器", "装备", 600000, 0, fee_charged=0
            )

    def seed_assets(self, *, stone=500000, goods_num=5, bind_num=0, state=0) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("seller", stone))
            conn.execute(
                "INSERT INTO back (user_id, goods_id, goods_name, goods_type, goods_num, bind_num, state) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                ("seller", 1001, "测试法器", "装备", goods_num, bind_num, state),
            )


if __name__ == "__main__":
    unittest.main()
