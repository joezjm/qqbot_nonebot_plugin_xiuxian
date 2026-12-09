from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.guishi_match_repository import (
    GuishiOrderMatchSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.migrations import apply_trade_guishi_match
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


class GuishiMatchRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "trade.db"
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.execute(
                "SELECT 1"


            )
            uow.execute("INSERT INTO guishi_info(user_id,stored_stone,items) VALUES('buyer',99,'{}')")
            uow.execute("INSERT INTO guishi_info(user_id,stored_stone,items) VALUES('seller',17,'{}')")
            uow.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,quantity,filled_quantity) VALUES('want','buyer',1001,'灵草','qiugou',30,8,2)"
            )
            uow.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,quantity,filled_quantity) VALUES('sell','seller',1001,'灵草','baitan',20,10,6)"
            )
            apply_trade_guishi_match(uow)
        self.repository = GuishiOrderMatchSqlRepository(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _info(self, user_id: str):
        with DatabaseUnitOfWork(self.database) as uow:
            row = uow.query_one("SELECT stored_stone,items FROM guishi_info WHERE user_id=?", (user_id,))
            return int(row["stored_stone"]), json.loads(row["items"])

    def test_match_and_replay_are_atomic(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE guishi_item SET quantity=12 WHERE id='sell'")
        first = self.repository.match(
            operation_id="match-1", qiugou_order_id="want", baitan_order_id="sell"
        )
        duplicate = self.repository.match(
            operation_id="match-1", qiugou_order_id="want", baitan_order_id="sell"
        )
        conflict = self.repository.match(
            operation_id="match-1", qiugou_order_id="other", baitan_order_id="sell"
        )
        self.assertEqual((first.status, first.quantity, first.amount), ("matched", 6, 120))
        self.assertEqual(first.price_refund, 60)
        self.assertEqual((duplicate.status, duplicate.quantity), ("duplicate", 6))
        self.assertEqual(duplicate.price_refund, 60)
        self.assertEqual(conflict.status, "operation_conflict")
        # The buyer bid 30 but the pair settled at the stall price 20: the 6*10
        # difference returns to the buyer instead of disappearing.
        self.assertEqual(self._info("buyer"), (159, {"1001": 6}))
        self.assertEqual(self._info("seller"), (137, {}))


    def test_legacy_match_operation_replays_without_settling_twice(self) -> None:
        legacy_result = {
            "status": "matched",
            "qiugou_order_id": "want",
            "baitan_order_id": "sell",
            "buyer_id": "buyer",
            "seller_id": "seller",
            "item_id": 1001,
            "item_name": "灵草",
            "quantity": 4,
            "amount": 80,
            "qiugou_completed": False,
            "baitan_completed": True,
        }
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute(
                "INSERT INTO guishi_match_operations(operation_id,payload,result) VALUES(?,?,?)",
                (
                    "guishi-match:want:sell",
                    json.dumps(["want", "sell"]),
                    json.dumps(legacy_result, ensure_ascii=False),
                ),
            )
        result = self.repository.match(
            operation_id="guishi-match:want:sell",
            qiugou_order_id="want",
            baitan_order_id="sell",
        )
        self.assertEqual((result.status, result.quantity, result.amount), ("duplicate", 4, 80))
        # A stored pre-refund operation replays through the defaulted field.
        self.assertEqual(result.price_refund, 0)
        self.assertEqual(self._info("buyer"), (99, {}))
        self.assertEqual(self._info("seller"), (17, {}))

    def test_application_owns_matching_and_trade_migration_is_routed(self) -> None:
        with DatabaseUnitOfWork(self.database) as uow:
            uow.execute("UPDATE guishi_item SET quantity=12 WHERE id='sell'")
        application = TradeApplication(self.database, self.database)
        result = application.guishi_match(
            operation_id="app-match", qiugou_order_id="want", baitan_order_id="sell"
        )
        self.assertTrue(result.matched)
        migrations = build_migrations()
        trade = {item.version for item in migrations_for_database(migrations, "trade_db")}
        game = {item.version for item in migrations_for_database(migrations, "game_db")}
        self.assertIn("trade.007", trade)
        self.assertNotIn("trade.007", game)


if __name__ == "__main__":
    unittest.main()
