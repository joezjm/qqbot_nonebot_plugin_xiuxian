from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_xianshi_listing,
    apply_trade_xianshi_removal,
)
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


class XianshiRemovalFeatureTests(unittest.TestCase):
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
        with DatabaseUnitOfWork(self.database) as uow:
            apply_trade_xianshi_listing(uow)
            apply_trade_xianshi_removal(uow)
        self.ids = SequenceIds()
        self.application = TradeApplication(
            self.database,
            Path(self.temp.name) / "trade.db",
            clock=FixedClock(),
            ids=self.ids,
        )

    def tearDown(self):
        self.temp.cleanup()

    def scalar(self, query, params=()):
        with db_backend.connection(self.database) as conn:
            row = conn.execute(query, params).fetchone()
            return row[0] if row else None

    def add_listing(self, listing_id, seller="seller", goods_id=1001, name="法器", quantity=2, price=600000):
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "INSERT INTO xianshi_item(id,user_id,goods_id,name,type,price,quantity) VALUES(?,?,?,?,?,?,?)",
                (listing_id, seller, goods_id, name, "装备", price, quantity),
            )


class XianshiRemovalMigrationRoutingTests(unittest.TestCase):
    def test_removal_operation_migration_is_game_database_only(self):
        migrations = build_migrations()
        game_versions = {item.version for item in migrations_for_database(migrations, "game_db")}
        trade_versions = {item.version for item in migrations_for_database(migrations, "trade_db")}
        self.assertIn("trade.012", game_versions)
        self.assertNotIn("trade.012", trade_versions)


if __name__ == "__main__":
    unittest.main()
