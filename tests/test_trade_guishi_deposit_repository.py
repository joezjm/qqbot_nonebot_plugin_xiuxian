from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from flask import Flask

from nonebot_plugin_xiuxian_2.features.trade.web import blueprint as trade_blueprint
from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.guishi_deposit_repository import (
    GuishiDepositSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_deposit,
    apply_trade_guishi_schema,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import (
    apply_platform_schema,
    build_migrations,
    migrations_for_database,
)


class GuishiDepositSqlRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.db"
        self.trade_database = root / "trade.db"
        with DatabaseUnitOfWork(self.game_database) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)", ("u", 1000))
            apply_platform_schema(uow)
            apply_trade_guishi_deposit(uow)
        with DatabaseUnitOfWork(self.trade_database) as uow:
            apply_trade_guishi_schema(uow)
        self.repository = GuishiDepositSqlRepository(
            self.game_database, self.trade_database
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self) -> tuple[int, int, int]:
        with DatabaseUnitOfWork(self.game_database) as uow:
            stone = int(
                uow.query_one("SELECT stone FROM user_xiuxian WHERE user_id=?", ("u",))["stone"]
            )
            operations = int(
                uow.query_one("SELECT COUNT(*) AS count FROM trade_guishi_deposit_operations")["count"]
            )
        with DatabaseUnitOfWork(self.trade_database) as uow:
            row = uow.query_one(
                "SELECT stored_stone FROM guishi_info WHERE user_id=?", ("u",)
            )
        return stone, int(row["stored_stone"]) if row is not None else 0, operations

    def deposit(self, operation_id: str = "deposit", amount: int = 600):
        return self.repository.deposit(
            operation_id=operation_id, user_id="u", amount=amount
        )


class TradeMigrationRoutingTests(unittest.TestCase):
    def test_guishi_deposit_schema_is_owned_by_the_correct_database(self) -> None:
        migrations = build_migrations()
        game_versions = {item.version for item in migrations_for_database(migrations, "game_db")}
        trade_versions = {item.version for item in migrations_for_database(migrations, "trade_db")}

        self.assertIn("trade.002", game_versions)
        self.assertNotIn("trade.003", game_versions)
        self.assertIn("trade.003", trade_versions)
        self.assertNotIn("trade.002", trade_versions)


if __name__ == "__main__":
    unittest.main()
