"""Durable creation continuations and actual transaction rollback evidence."""
from datetime import datetime, timezone
from pathlib import Path
from tests import mysql_client
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.trade.guishi_immediate_match import GuishiMatchFailure
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_immediate_match, apply_trade_guishi_match,
    apply_trade_guishi_match_statistics, apply_trade_guishi_qiugou,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class GuishiImmediateMatchTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.game, self.trade, self.player = [self.root / f"{name}.db" for name in ("game", "trade", "player")]
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1"
)
            uow.execute("INSERT INTO back(user_id,goods_id,goods_num,bind_num,update_time,state) VALUES('seller',1001,10,0,'old',0)")
        with DatabaseUnitOfWork(self.trade) as uow:
            uow.execute("SELECT 1"
)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO guishi_info(user_id,stored_stone,items) VALUES('buyer',1000,'{}')")
            apply_trade_guishi_qiugou(uow)
            apply_trade_guishi_match(uow)
            apply_trade_guishi_immediate_match(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_trade_guishi_match_statistics(uow)
        self.app = self.restart()

    def tearDown(self):
        self.directory.cleanup()

    def restart(self):
        clock = SimpleNamespace(now=lambda: datetime(2026, 11, 21, 13, tzinfo=timezone.utc))
        return TradeApplication(self.game, self.trade, player_database=self.player, clock=clock)

    def query(self, database, sql, params=()):
        with mysql_client.connect(database) as connection:
            return connection.execute(sql, params).fetchall()

    def write(self, database, sql, params=()):
        with mysql_client.connect(database) as connection:
            connection.execute(sql, params)

    def snapshot(self):
        return (
            tuple(self.query(self.trade, f"SELECT * FROM {table} ORDER BY 1"))
            for table in ("guishi_info", "guishi_item", "guishi_order_create_operations", "guishi_match_operations",
                          "guishi_immediate_match_requests")
        )

    def state(self):
        return tuple(self.snapshot()) + (tuple(self.query(self.game, "SELECT * FROM back")),
                                         tuple(self.query(self.player, "SELECT * FROM statistics ORDER BY user_id")))

    def create(self, kind="qiugou", *, immediate=True):
        method = self.app.guishi_qiugou if kind == "qiugou" else self.app.guishi_baitan
        return method(operation_id=f"create-{kind}", user_id="buyer" if kind == "qiugou" else "seller",
                      item_id=1001, item_name="灵草", price=20, quantity=2, max_orders=10, immediate_match=immediate)

    def seed_counterpart(self, order_id, kind, price=20, quantity=1):
        self.write(self.trade, "INSERT INTO guishi_item VALUES(?,?,?,?,?,?,?,0)",
                   (order_id, "seller" if kind == "baitan" else "buyer", 1001, "灵草", kind, price, quantity))

    def test_new_migrations_are_routed_idempotent_and_preserve_statistics(self):
        migrations = build_migrations()
        for database, expected in (("trade_db", {"trade.015"}), ("player_db", {"trade.016"}), ("game_db", set())):
            actual = {m.version for m in migrations_for_database(migrations, database)} & {"trade.015", "trade.016"}
            self.assertEqual(actual, expected)
        self.write(self.player, 'INSERT INTO statistics(user_id,"鬼市售出次数") VALUES(\'seller\',7)')
        with DatabaseUnitOfWork(self.player) as uow:
            apply_trade_guishi_match_statistics(uow)
        with DatabaseUnitOfWork(self.trade) as uow:
            apply_trade_guishi_immediate_match(uow)
        self.assertEqual(self.query(self.player, 'SELECT "鬼市售出次数" FROM statistics'), [(7,)])


if __name__ == "__main__":
    unittest.main()
