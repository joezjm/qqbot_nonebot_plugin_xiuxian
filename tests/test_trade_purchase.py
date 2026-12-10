from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from tests.test_db_backend import db_backend

from nonebot_plugin_xiuxian_2.features.trade.trade_repository import TradeRepository
from nonebot_plugin_xiuxian_2.features.trade.repository import LegacyTradeFeatureRepository


def test_trade_facade_has_no_xianshi_purchase_compatibility_service():
    trade = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.trade.presentation.trade_commands"
    )
    assert not hasattr(trade, "_xianshi_purchase_service_instance")


def test_xianshi_purchase_handler_uses_feature_application():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
    ).read_text(encoding="utf-8")
    assert "trade_application.purchase(" in source
    assert "_xianshi_purchase_service().purchase(" not in source


def test_xianshi_purchase_handler_has_no_legacy_service_import():
    source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
    text = source.read_text(encoding="utf-8")
    assert "trade_application.purchase(" in text
    assert "_xianshi_purchase_service().purchase(" not in text
    assert "XianshiPurchaseService" not in text


class TradePurchaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "trade-flow.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("buyer", 1000))
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s)", ("seller", 100))
        self.repository = TradeRepository(self.database, max_goods_num=99)
        self.repository.initialize()
        self.listing_id = self.repository.add_xianshi_item(
            "seller", 1001, "测试法器", "装备", 200, 3
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def scalar(self, sql, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None

    def assert_unchanged(self) -> None:
        self.assertEqual(
            self.scalar("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("buyer",)),
            1000,
        )
        self.assertEqual(
            self.scalar("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("seller",)),
            100,
        )
        self.assertEqual(
            self.scalar("SELECT quantity FROM xianshi_item WHERE id=%s", (self.listing_id,)),
            3,
        )
        self.assertIsNone(
            self.scalar("SELECT goods_num FROM back WHERE user_id=%s", ("buyer",))
        )


if __name__ == "__main__":
    unittest.main()
