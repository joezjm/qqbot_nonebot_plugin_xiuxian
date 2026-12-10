from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.trade.trade_repository import TradeRepository
from tests.test_db_backend import db_backend


class XianshiRemovalTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "xianshi-removal.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
        self.repository = TradeRepository(self.database, max_goods_num=10)
        self.repository.initialize()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None


    def test_inventory_full_keeps_listing_and_inventory_unchanged(self) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO back (user_id, goods_id, goods_name, goods_type, goods_num) "
                "VALUES (%s, %s, %s, %s, %s)",
                ("seller", 1001, "测试法器", "装备", 9),
            )
        listing_id = self.repository.add_xianshi_item(
            "seller", 1001, "测试法器", "装备", 600000, 2
        )
        result = self.repository.remove_xianshi_listing("remove-full", listing_id)

        self.assertEqual(result.status, "inventory_full")
        self.assertEqual(self.scalar("SELECT quantity FROM xianshi_item WHERE id=%s", (listing_id,)), 2)
        self.assertEqual(
            self.scalar("SELECT goods_num FROM back WHERE user_id=%s AND goods_id=%s", ("seller", 1001)), 9
        )


    def test_name_removal_inventory_failure_keeps_all_rows(self) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO back (user_id, goods_id, goods_name, goods_type, goods_num) "
                "VALUES (%s, %s, %s, %s, %s)",
                ("seller", 1001, "测试法器", "装备", 9),
            )
        first = self.repository.add_xianshi_item(
            "seller", 1001, "测试法器", "装备", 600000, 1
        )
        second = self.repository.add_xianshi_item(
            "seller", 1001, "测试法器", "装备", 700000, 1
        )

        result = self.repository.remove_xianshi_by_name(
            "remove-name-full", "seller", "测试法器", 2
        )

        self.assertEqual(result.status, "inventory_full")
        self.assertEqual(self.scalar("SELECT quantity FROM xianshi_item WHERE id=%s", (first,)), 1)
        self.assertEqual(self.scalar("SELECT quantity FROM xianshi_item WHERE id=%s", (second,)), 1)


if __name__ == "__main__":
    unittest.main()
