from __future__ import annotations

from uuid import uuid4

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.migrations import apply_trade_xianshi_listing
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from tests.test_db_backend import db_backend


class FixedClock:
    def now(self):
        return datetime(2026, 9, 24, 12, 0, tzinfo=timezone.utc)


class SequenceIds:
    def __init__(self):
        self.value = 0

    def new_id(self):
        self.value += 1
        return f"{self.value:032x}"


def _unique(prefix: str) -> str:
    """An operation id or user of this run only: receipt tables keep earlier rows."""
    return f"{prefix}-{uuid4().hex[:12]}"

class XianshiListingFeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO user_xiuxian(user_id,stone,user_stamina) VALUES ('seller',1000000,100)")
            conn.execute("INSERT INTO back(user_id,goods_id,goods_num) VALUES('seller',1001,5)")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_trade_xianshi_listing(uow)
        self.ids = SequenceIds()
        self.application = TradeApplication(
            self.database,
            Path(self.temp.name) / "trade.db",
            clock=FixedClock(),
            ids=self.ids,
        )

    def tearDown(self):
        self.temp.cleanup()

    def list_items(
        self, operation_id="list-1", *, price=600000, quantity=2, stamina_cost=0
    ):
        return self.application.xianshi_list_items(
            operation_id=operation_id,
            seller_id="seller",
            goods_id=1001,
            name="法器",
            goods_type="装备",
            price=price,
            quantity=quantity,
            stamina_cost=stamina_cost,
        )

    def list_system_item(self, operation_id, *, price=600000, quantity=-1):
        return self.application.xianshi_list_system_item(
            operation_id=operation_id,
            goods_id=1001,
            name="法器",
            goods_type="装备",
            price=price,
            quantity=quantity,
        )

    def scalar(self, query):
        with db_backend.connection(self.database) as conn:
            return conn.execute(query).fetchone()[0]


    def test_migration_upgrades_historical_operation_table(self):
        other = Path(self.temp.name) / "old.db"
        with db_backend.transaction(other) as conn:
            conn.execute(
                "SELECT 1"


            )
        with DatabaseUnitOfWork(other) as uow:
            apply_trade_xianshi_listing(uow)
        with db_backend.connection(other) as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(xianshi_listing_operations)")}
        self.assertIn("stamina_cost", columns)

    def test_fast_stamina_shortfall_leaves_all_assets_unchanged(self):
        with db_backend.transaction(self.database) as conn:
            conn.execute("UPDATE user_xiuxian SET user_stamina=9")

        result = self.list_items("fast-list-short", stamina_cost=10)

        self.assertEqual(result.status, "stamina_insufficient")
        self.assertEqual(self.scalar("SELECT user_stamina FROM user_xiuxian"), 9)
        self.assertEqual(self.scalar("SELECT stone FROM user_xiuxian"), 1000000)
        self.assertEqual(self.scalar("SELECT goods_num FROM back"), 5)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_item WHERE user_id='seller'"), 0)
    def test_fast_stone_shortfall_does_not_consume_stamina_or_stock(self):
        with db_backend.transaction(self.database) as conn:
            conn.execute("UPDATE user_xiuxian SET stone=119999")

        result = self.list_items("fast-list-no-stone", stamina_cost=10)

        self.assertEqual(result.status, "stone_insufficient")
        self.assertEqual(self.scalar("SELECT user_stamina FROM user_xiuxian"), 100)
        self.assertEqual(self.scalar("SELECT stone FROM user_xiuxian"), 119999)
        self.assertEqual(self.scalar("SELECT goods_num FROM back"), 5)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_item WHERE user_id='seller'"), 0)
    def test_rejections_leave_both_assets_unchanged(self):
        with db_backend.transaction(self.database) as conn:
            conn.execute("UPDATE user_xiuxian SET stone=100 WHERE user_id='seller'")
        result = self.list_items()
        self.assertEqual(result.status, "stone_insufficient")
        self.assertEqual(self.scalar("SELECT goods_num FROM back WHERE user_id='seller'"), 5)
        self.assertEqual(self.scalar("SELECT COUNT(*) FROM xianshi_item WHERE user_id='seller'"), 0)

        with db_backend.transaction(self.database) as conn:
            conn.execute("UPDATE user_xiuxian SET stone=1000000 WHERE user_id='seller'")
            conn.execute("UPDATE back SET goods_num=1 WHERE user_id='seller'")
        result = self.list_items(operation_id="list-2")
        self.assertEqual(result.status, "stock_insufficient")
        self.assertEqual(self.scalar("SELECT stone FROM user_xiuxian WHERE user_id='seller'"), 1000000)


class XianshiListingMigrationRoutingTests(unittest.TestCase):
    def test_listing_operation_migration_is_game_database_only(self):
        migrations = build_migrations()
        game_versions = {
            item.version for item in migrations_for_database(migrations, "game_db")
        }
        trade_versions = {
            item.version for item in migrations_for_database(migrations, "trade_db")
        }

        self.assertIn("trade.010", game_versions)
        self.assertNotIn("trade.010", trade_versions)


if __name__ == "__main__":
    unittest.main()
