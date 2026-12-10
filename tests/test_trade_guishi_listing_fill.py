from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.guishi_listing_fill import (
    GuishiListingFillService,
)
from nonebot_plugin_xiuxian_2.features.trade.guishi_match_repository import (
    GuishiOrderMatchSqlRepository, GuishiMatchResult,
)


class GuishiListingFillTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database = root / "game.sqlite3"
        self.trade_database = root / "trade.sqlite3"
        mysql_client.connect(self.game_database).close()
        with mysql_client.connect(self.trade_database) as connection:
            connection.execute(
                "SELECT 1"


            )
            connection.execute(
                "SELECT 1"
            )
            connection.execute(
                "SELECT 1"


            )
            connection.execute(
                "SELECT 1"


            )
        self.repository = GuishiOrderMatchSqlRepository(self.trade_database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _order(
        self,
        order_id: str,
        *,
        user_id: str,
        item_type: str,
        price: int,
        quantity: int,
        filled: int = 0,
        item_name: str = "灵草",
        item_id: int = 1001,
        created_at: str | None = None,
    ) -> None:
        with mysql_client.connect(self.trade_database) as connection:
            connection.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,"
                "quantity,filled_quantity) VALUES(?,?,?,?,?,?,?,?)",
                (order_id, user_id, item_id, item_name, item_type, price, quantity, filled),
            )
            if created_at is not None:
                connection.execute(
                    "INSERT INTO guishi_order_create_operations("
                    "operation_id,payload,order_id,order_type,amount,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (
                        f"create-{order_id}",
                        "[]",
                        order_id,
                        "qiugou" if item_type in {"qiugou", "求购"} else "baitan",
                        price * quantity,
                        created_at,
                    ),
                )

    def _account(self, user_id: str) -> tuple[int, dict[str, int]]:
        with mysql_client.connect(self.trade_database) as connection:
            row = connection.execute(
                "SELECT stored_stone,items FROM guishi_info WHERE user_id=?", (user_id,)
            ).fetchone()
        if row is None:
            return 0, {}
        return int(row[0]), json.loads(row[1] or "{}")

    def _seed_stone(self, user_id: str, amount: int) -> None:
        with mysql_client.connect(self.trade_database) as connection:
            connection.execute(
                "INSERT INTO guishi_info(user_id,stored_stone,items) VALUES(?,?,'{}') "
                "ON CONFLICT(user_id) DO UPDATE SET stored_stone=?",
                (user_id, amount, amount),
            )

    def _rows(self) -> list[tuple[str, int, int]]:
        with mysql_client.connect(self.trade_database) as connection:
            return [
                (str(row[0]), int(row[1]), int(row[2]))
                for row in connection.execute(
                    "SELECT id,quantity,COALESCE(filled_quantity,0) FROM guishi_item ORDER BY id"
                ).fetchall()
            ]

    def _service(self) -> GuishiListingFillService:
        return GuishiListingFillService(self.trade_database, match=self.repository.match)


    def test_missing_listing_is_a_noop(self) -> None:
        self.assertEqual([], self._service().fill(baitan_order_id="absent"))


    def test_missing_trade_database_is_not_created(self) -> None:
        missing = Path(self.temp_dir.name) / "absent.sqlite3"
        service = GuishiListingFillService(missing, match=self.repository.match)

        self.assertEqual([], service.fill(baitan_order_id="stall"))
        self.assertFalse(missing.exists())


class GuishiListingFillWiringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.command_source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
        ).read_text(encoding="utf-8")

    def _slice(self, start: str, end: str) -> str:
        begin = self.command_source.index(start)
        return self.command_source[begin : self.command_source.index(end, begin)]

    def test_stall_handler_matches_standing_buy_orders(self) -> None:
        handler = self._slice("async def guishi_baitan_", "@guishi_shoutan.handle")

        self.assertIn("trade_application.guishi_baitan(", handler)
        self.assertIn("_resume_guishi_match_reply(order_id)", handler)
        self.assertNotIn("match_guishi_orders(", handler)

    def test_both_match_paths_share_one_statistics_recorder(self) -> None:
        sweep = self._slice("async def process_guishi_transactions", "@scheduler.scheduled_job")

        self.assertIn("_record_guishi_match_event(result", sweep)
        self.assertNotIn('"鬼市成交"', sweep)


if __name__ == "__main__":
    unittest.main()
