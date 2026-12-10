from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
from threading import Barrier
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.trade.application import TradeApplication
from nonebot_plugin_xiuxian_2.features.trade.migrations import (
    apply_trade_guishi_order_cancel,
    apply_trade_guishi_qiugou,
    apply_trade_guishi_schema,
    apply_trade_guishi_withdraw,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class FixedClock:
    def __init__(self, moment):
        self.moment = moment

    def now(self):
        return self.moment


class GuishiBusinessTimeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.game = Path(self.directory.name) / "game.db"
        self.trade = Path(self.directory.name) / "trade.db"
        self.clock = FixedClock(datetime(2026, 11, 17, 13, tzinfo=timezone.utc))
        with DatabaseUnitOfWork(self.game, immediate=True) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('buyer',1000)")
            apply_trade_guishi_withdraw(uow)
        with DatabaseUnitOfWork(self.trade, immediate=True) as uow:
            apply_trade_guishi_schema(uow)
            apply_trade_guishi_qiugou(uow)
            apply_trade_guishi_order_cancel(uow)
            uow.execute(
                "SELECT 1"

            )
            uow.execute("INSERT INTO guishi_info VALUES('buyer',100,'{}')")
        self.application = TradeApplication(self.game, self.trade, clock=self.clock)

    def state(self):
        with DatabaseUnitOfWork(self.trade, read_only=True) as uow:
            balance = uow.query_one("SELECT stored_stone FROM guishi_info WHERE user_id='buyer'")["stored_stone"]
            orders = uow.query_all("SELECT * FROM guishi_item ORDER BY id")
            creates = uow.query_all("SELECT * FROM guishi_order_create_operations ORDER BY operation_id")
            cancels = uow.query_all("SELECT * FROM guishi_order_cancel_operations ORDER BY operation_id")
        with DatabaseUnitOfWork(self.game, read_only=True) as uow:
            wallet = uow.query_one("SELECT stone FROM user_xiuxian WHERE user_id='buyer'")["stone"]
            withdrawals = uow.query_all("SELECT * FROM trade_guishi_withdraw_operations ORDER BY operation_id")
        return balance, orders, creates, cancels, wallet, withdrawals

    def seed_order(self, order_id, anchor, *, kind="qiugou"):
        with DatabaseUnitOfWork(self.trade, immediate=True) as uow:
            uow.execute("INSERT INTO guishi_item VALUES(?,'buyer',1001,'herb',?,20,3,1)", (order_id, kind))
            if anchor is not None:
                uow.execute(
                    "INSERT INTO guishi_order_create_operations VALUES(?, '[]', ?, ?, 60, ?)",
                    (f"create-{order_id}", order_id, kind, anchor),
                )


    def test_local_midnight_does_not_shorten_the_next_day_buy_order_promise(self):
        self.seed_order("after-midnight", "2026-11-17T16:01:00+00:00")
        self.clock.moment = datetime(2026, 11, 18, 0, tzinfo=timezone.utc)
        before = self.state()
        self.assertEqual([], self.application.guishi_expire_qiugou())
        self.assertIn("11-19 08:00（剩余 24小时0分）", self.application.guishi_order_status_lines("buyer")["qiugou"][0])
        self.assertEqual(before, self.state())
        self.clock.moment = datetime(2026, 11, 19, 0, tzinfo=timezone.utc)
        self.assertEqual(["after-midnight"], [r.order_id for r in self.application.guishi_expire_qiugou()])

    def test_overnight_stall_deadline_matches_the_next_cleanup_instead_of_the_next_calendar_day(self):
        self.seed_order("overnight", "2026-11-17T17:00:00+00:00", kind="baitan")
        self.clock.moment = datetime(2026, 11, 17, 23, tzinfo=timezone.utc)
        self.assertIn("截止：11-18 08:00（剩余 1小时0分）", self.application.guishi_order_status_lines("buyer")["baitan"][0])


    def test_explicit_utc_business_zone_is_used_for_both_policy_and_deadline(self):
        application = TradeApplication(self.game, self.trade, clock=self.clock, business_timezone="UTC")
        self.seed_order("utc", "2026-11-17 13:00:00")
        self.clock.moment = datetime(2026, 11, 18, 0, tzinfo=timezone.utc)
        self.assertEqual([], application.guishi_expire_qiugou())
        self.assertIn("剩余 8小时0分", application.guishi_order_status_lines("buyer")["qiugou"][0])
        self.clock.moment = datetime(2026, 11, 20, 16, tzinfo=timezone.utc)
        self.assertEqual("weekend_closed", application.guishi_withdraw(operation_id="utc-friday", user_id="buyer", amount=50).status)

    def test_naive_utc_clock_does_not_discard_the_local_deadline_offset(self):
        self.seed_order("naive-clock", "2026-11-17 13:00:00")
        self.clock.moment = datetime(2026, 11, 18, 0)
        self.assertEqual(["naive-clock"], [r.order_id for r in self.application.guishi_expire_qiugou()])


if __name__ == "__main__":
    unittest.main()
