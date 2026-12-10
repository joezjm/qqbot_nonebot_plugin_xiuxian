from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.guishi_baitan_repository import (
    GuishiBaitanSqlRepository,
)
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_immediate_match, apply_trade_guishi_qiugou,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class FixedOrderIds:
    def __init__(self, *values: str) -> None:
        self.values = list(values)

    def new_id(self) -> str:
        return self.values.pop(0)


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 24, 12, 34, 56, tzinfo=timezone.utc)


class GuishiBaitanRepositoryTests(unittest.TestCase):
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
                "INSERT INTO back(user_id,goods_id,goods_num,bind_num,state) VALUES(?,?,?,?,?)",
                ("seller", 1001, 8, 2, 1),
            )
        with DatabaseUnitOfWork(self.trade_database) as uow:
            uow.execute(
                "SELECT 1"
            )
            uow.execute(
                "SELECT 1"


            )
            apply_trade_guishi_qiugou(uow)
            apply_trade_guishi_immediate_match(uow)
        self.repository = GuishiBaitanSqlRepository(
            self.game_database,
            self.trade_database,
            order_ids=FixedOrderIds("1001", "1002"),
            clock=FixedClock(),
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self) -> tuple[int, int, int]:
        with DatabaseUnitOfWork(self.game_database) as uow:
            inventory = uow.query_one(
                "SELECT goods_num,bind_num FROM back WHERE user_id='seller' AND goods_id=1001"
            )
        with DatabaseUnitOfWork(self.trade_database) as uow:
            orders = uow.query_one(
                "SELECT COUNT(*) AS count FROM guishi_item WHERE item_type='baitan'"
            )
            operations = uow.query_one(
                "SELECT COUNT(*) AS count FROM guishi_order_create_operations"
            )
        return int(inventory["goods_num"]), int(inventory["bind_num"]), int(orders["count"]) + int(operations["count"])

    def create(
        self,
        operation_id: str = "create",
        quantity: int = 4,
        max_orders: int = 10,
        immediate: bool = False,
    ):
        return self.repository.create(
            operation_id=operation_id,
            user_id="seller",
            item_id=1001,
            item_name="灵草",
            price=20,
            quantity=quantity,
            max_orders=max_orders,
            immediate_match=immediate,
        )

    def test_creation_reserves_tradeable_inventory_and_replays(self) -> None:
        first = self.create("same")
        replay = self.create("same")
        conflict = self.repository.create(
            operation_id="same",
            user_id="seller",
            item_id=1001,
            item_name="灵草",
            price=21,
            quantity=4,
            max_orders=10,
        )

        self.assertEqual((first.status, replay.status, conflict.status), ("created", "duplicate", "operation_conflict"))
        self.assertEqual((first.quantity, replay.order_id), (4, first.order_id))
        self.assertEqual(self.state(), (4, 2, 2))

    def test_limit_and_tradeable_stock_rejections_do_not_mutate(self) -> None:
        first = self.create("first", quantity=4)
        limited = self.create("limit", quantity=1, max_orders=1)
        unavailable = self.create("poor", quantity=4, max_orders=10)

        self.assertEqual(first.status, "created")
        self.assertEqual(limited.status, "limit_reached")
        self.assertEqual(unavailable.status, "stock_insufficient")
        self.assertEqual(self.state(), (4, 2, 2))


    def test_old_message_receipt_replays_when_closed_and_out_of_inventory(self) -> None:
        first = self.create("guishi-order:baitan:message:seller:1001:20:7", quantity=7)
        replay = self.repository.create(
            operation_id="guishi-order:baitan:message:seller", user_id="seller", item_id=1001,
            item_name="灵草", price=20, quantity=7, max_orders=10, creation_open=False,
            cap_to_stock=True,
        )
        self.assertEqual((replay.status, replay.order_id, replay.quantity), ("duplicate", first.order_id, 7))
        self.assertEqual(self.state(), (1, 1, 2))

    def test_cap_keeps_requested_payload_and_returns_committed_quantity(self) -> None:
        args = dict(operation_id="guishi-order:baitan:message:seller", user_id="seller",
                    item_id=1001, item_name="灵草", price=20, quantity=10, max_orders=1,
                    cap_to_stock=True)
        first = self.repository.create(**args)
        replay = self.repository.create(**args, creation_open=False)
        self.assertEqual((first.status, first.quantity, replay.status, replay.quantity), ("created", 7, "duplicate", 7))
        self.assertEqual(self.state(), (1, 1, 2))
        args["quantity"] = 9
        self.assertEqual(self.repository.create(**args).status, "operation_conflict")

    def test_legacy_capped_receipt_does_not_guess_missing_requested_quantity(self) -> None:
        first = self.create("guishi-order:baitan:message:seller:1001:20:4", quantity=4)
        result = self.repository.create(
            operation_id="guishi-order:baitan:message:seller", user_id="seller", item_id=1001,
            item_name="灵草", price=20, quantity=7, max_orders=10, cap_to_stock=True,
        )
        self.assertEqual((first.status, result.status), ("created", "operation_conflict"))
        self.assertEqual(self.state(), (4, 2, 2))

    def test_order_id_conflict_retries(self) -> None:
        with DatabaseUnitOfWork(self.trade_database) as uow:
            uow.execute(
                "INSERT INTO guishi_item(id,user_id,item_id,item_name,item_type,price,quantity) "
                "VALUES(?,?,?,?,?,?,?)",
                ("1001", "other", 1001, "灵草", "baitan", 20, 1),
            )
        result = self.create("retry", quantity=2)
        self.assertEqual(result.status, "created")
        self.assertEqual(result.order_id, "1002")

    def test_application_default_uses_feature_owned_repository(self) -> None:
        result = TradeApplication(
            self.game_database,
            self.trade_database,
            clock=FixedClock(),
        ).guishi_baitan(
            operation_id="application",
            user_id="seller",
            item_id=1001,
            item_name="灵草",
            price=20,
            quantity=3,
            max_orders=10,
        )
        self.assertEqual(result.status, "created")
        self.assertEqual(self.state(), (5, 2, 2))


if __name__ == "__main__":
    unittest.main()
