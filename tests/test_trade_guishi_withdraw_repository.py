from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.guishi_stone_rules import withdrawal_fee
from nonebot_plugin_xiuxian_2.features.trade.guishi_withdraw_repository import (
    GuishiWithdrawSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_schema,
    apply_trade_guishi_withdraw,
)
from nonebot_plugin_xiuxian_2.features.trade.web import blueprint as trade_blueprint
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import (
    apply_platform_schema,
    build_migrations,
    migrations_for_database,
)


class FixedClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


SATURDAY = datetime(2026, 9, 26, 12, tzinfo=timezone.utc)
MONDAY = datetime(2026, 9, 28, 12, tzinfo=timezone.utc)


class GuishiWithdrawSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.db"
        self.trade_database = root / "trade.db"
        self.clock = FixedClock(SATURDAY)
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)", ("u", 1000))
            apply_platform_schema(uow)
            apply_trade_guishi_withdraw(uow)
        with DatabaseUnitOfWork(self.trade_database) as uow:
            apply_trade_guishi_schema(uow)
            uow.execute(
                "INSERT INTO guishi_info(user_id,stored_stone,items) VALUES(?,?,?)",
                ("u", 800, "{}"),
            )
        self.application = TradeApplication(
            self.game_database, self.trade_database, clock=self.clock
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self) -> tuple[int, int, int]:
        with DatabaseUnitOfWork(self.game_database) as uow:
            stone = int(
                uow.query_one("SELECT stone FROM user_xiuxian WHERE user_id=?", ("u",))["stone"]
            )
            operations = int(
                uow.query_one(
                    "SELECT COUNT(*) AS count FROM trade_guishi_withdraw_operations"
                )["count"]
            )
        with DatabaseUnitOfWork(self.trade_database) as uow:
            stored = int(
                uow.query_one(
                    "SELECT stored_stone FROM guishi_info WHERE user_id=?", ("u",)
                )["stored_stone"]
            )
        return stone, stored, operations

    def withdraw(self, operation_id: str = "withdraw", amount: int = 500):
        return self.application.guishi_withdraw(
            operation_id=operation_id, user_id="u", amount=amount
        )


class GuishiWithdrawRuleTests(unittest.TestCase):
    def test_fee_schedule_keeps_historical_dynamic_bands(self) -> None:
        self.assertEqual(withdrawal_fee(1_000_000_000, 100), 20)
        self.assertEqual(withdrawal_fee(20_000_000_000, 100), 25)
        self.assertEqual(withdrawal_fee(200_000_000_000, 100), 80)


class TradeWithdrawMigrationRoutingTests(unittest.TestCase):
    def test_guishi_withdraw_operations_are_owned_by_game_database(self) -> None:
        migrations = build_migrations()
        game_versions = {
            item.version for item in migrations_for_database(migrations, "game_db")
        }
        trade_versions = {
            item.version for item in migrations_for_database(migrations, "trade_db")
        }

        self.assertIn("trade.004", game_versions)
        self.assertNotIn("trade.004", trade_versions)


if __name__ == "__main__":
    unittest.main()
