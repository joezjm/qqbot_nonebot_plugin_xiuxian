from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.trade.trade_repository import TradeRepository
from tests.test_db_backend import db_backend


class XianshiListingStaminaTransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "xianshi-stamina.sqlite3"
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
            {
                "goods_id": 1001,
                "name": "Test weapon",
                "goods_type": "equipment",
                "price": 600000,
                "quantity": 2,
            },
            {
                "goods_id": 1002,
                "name": "Test herb",
                "goods_type": "herb",
                "price": 800000,
                "quantity": 1,
            },
        ]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None

    def seed_assets(
        self, *, stone: int = 500000, stamina: int = 100, first: int = 3,
        second: int = 2,
    ) -> None:
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO user_xiuxian VALUES (%s, %s, %s)",
                ("seller", stone, stamina),
            )
            conn.executemany(
                "INSERT INTO back "
                "(user_id, goods_id, goods_name, goods_type, goods_num) "
                "VALUES (%s, %s, %s, %s, %s)",
                (
                    ("seller", 1001, "Test weapon", "equipment", first),
                    ("seller", 1002, "Test herb", "herb", second),
                ),
            )

    def assert_assets(
        self, *, stone: int, stamina: int, first: int, second: int,
        listings: int,
    ) -> None:
        self.assertEqual(
            self.scalar(
                "SELECT stone FROM user_xiuxian WHERE user_id=%s", ("seller",)
            ),
            stone,
        )
        self.assertEqual(
            self.scalar(
                "SELECT user_stamina FROM user_xiuxian WHERE user_id=%s",
                ("seller",),
            ),
            stamina,
        )
        self.assertEqual(
            self.scalar("SELECT goods_num FROM back WHERE goods_id=%s", (1001,)),
            first,
        )
        self.assertEqual(
            self.scalar("SELECT goods_num FROM back WHERE goods_id=%s", (1002,)),
            second,
        )
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_item"), listings)

    def add_fast(self, operation_id: str, *, stamina_cost: int = 10):
        return self.repository.add_xianshi_items(
            operation_id,
            "seller",
            1001,
            "Test weapon",
            "equipment",
            600000,
            2,
            fee_charged=120000,
            consume_assets=True,
            stamina_cost=stamina_cost,
        )

    def add_plan(self, operation_id: str, *, stamina_cost: int = 30):
        return self.repository.add_xianshi_plan_items(
            operation_id,
            "seller",
            self.plan,
            fee_charged=200000,
            consume_assets=True,
            stamina_cost=stamina_cost,
        )


    def test_commands_do_not_precharge_or_manually_refund_stamina(self) -> None:
        source_path = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
        )
        source = source_path.read_text(encoding="utf-8")
        auto_start = source.index("@xianshi_auto_add.handle")
        auto_end = source.index("@xianshi_fast_add.handle", auto_start)
        fast_start = auto_end
        fast_end = source.index("@xiuxian_shop_view.handle", fast_start)

        for command in (source[auto_start:auto_end], source[fast_start:fast_end]):
            self.assertIn("Cooldown(cd_time=0)", command)
            self.assertNotIn("stamina_cost=", command.split("async def", 1)[0])
            self.assertNotIn("update_user_stamina", command)


if __name__ == "__main__":
    unittest.main()
