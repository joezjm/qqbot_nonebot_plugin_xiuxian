from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.guishi_cancel_repository import (
    GuishiOrderCancelSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_order_cancel,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 24, 12, 34, 56, tzinfo=timezone.utc)


class GuishiCancelRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.db"
        self.trade_database = root / "trade.db"
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute(
                "SELECT 1"


            )
            uow.execute(
                "INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,bind_num,state) "
                "VALUES(?,?,?,?,?,?,?)",
                ("seller", 1001, "灵草", "药材", 4, 0, 0),
            )
        with DatabaseUnitOfWork(self.trade_database) as uow:
            uow.execute(
                "SELECT 1"

            )
            uow.execute(
                "SELECT 1"


            )
            uow.execute(
                "INSERT INTO guishi_info(user_id,stored_stone,items) VALUES(?,?,?)",
                ("buyer", 10, "{}"),
            )
            uow.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,quantity,filled_quantity) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("q1", "buyer", 2001, "灵石草", "qiugou", 10, 5, 2),
            )
            uow.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,quantity,filled_quantity) "
                "VALUES(?,?,?,?,?,?,?,?)",
                ("b1", "seller", 1001, "灵草", "baitan", 20, 6, 2),
            )
            apply_trade_guishi_order_cancel(uow)
        self.repository = GuishiOrderCancelSqlRepository(
            self.game_database,
            self.trade_database,
            clock=FixedClock(),
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


    def test_trade_cancel_migration_is_trade_db_only(self) -> None:
        migrations = build_migrations()
        game = {
            migration.version
            for migration in migrations_for_database(migrations, "game_db")
        }
        trade = {
            migration.version
            for migration in migrations_for_database(migrations, "trade_db")
        }
        self.assertIn("trade.006", trade)
        self.assertNotIn("trade.006", game)


if __name__ == "__main__":
    unittest.main()
