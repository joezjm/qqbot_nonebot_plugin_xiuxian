from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.trade.presentation.transaction_service import (
    AuctionSessionService,
)
from nonebot_plugin_xiuxian_2.features.auction.session_start_application import (
    AuctionSessionStartApplication,
)
from nonebot_plugin_xiuxian_2.features.auction.migrations import (
    apply_auction_player_queue,
    apply_auction_queue_operations,
    apply_auction_settlement,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def test_trade_facade_defers_auction_session_service_construction():
    trade = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.trade.presentation.trade_commands"
    )
    assert trade._auction_session_service_instance is None
    assert trade._auction_session_start_application_instance is None


def test_auction_session_uses_lazy_game_trade_resolver():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/trade/presentation/trade_commands.py'
    ).read_text(encoding="utf-8")
    assert "_auction_session_service_instance = None" in source
    assert "def _auction_session_service(" in source
    assert "get_paths().game_db" in source
    assert "get_paths().trade_db" in source
    assert "bind_auction_repository(_auction_bid_repository, _auction_session_service)" in source
    assert "return _auction_session_start_application()" in source
    assert "auction_session_service=_auction_session_service" in source
    assert "auction_session_start_application=_auction_session_start_application" in source
    assert "def _auction_session_start_application(" in source
    assert "auction_session_service = AuctionSessionService(" not in source


class FixedClock:
    def now(self):
        from datetime import datetime, timezone

        return datetime(2026, 9, 24, 12, 34, 56, tzinfo=timezone.utc)


class FixedRandom:
    def __init__(self):
        self.calls = 0

    def sample(self, values, count):
        self.calls += 1
        return list(values)[:count]


class AuctionSessionStartTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.trade = root / "trade.sqlite3"
        with DatabaseUnitOfWork(self.game) as uow:
            apply_auction_settlement(uow)
            apply_auction_queue_operations(uow)
        with DatabaseUnitOfWork(self.trade) as uow:
            apply_auction_player_queue(uow)
        with db_backend.transaction(self.trade) as conn:
            conn.execute(
                "INSERT INTO auction_player_upload VALUES (%s,%s,%s,%s,%s)",
                ("seller", 1001, "玩家法器", 600000, "卖家"),
            )
        self.service = AuctionSessionService(self.game, self.trade, 99)
        self.system = [{"item_id": 2001, "name": "系统丹药", "start_price": 800000}]

    def tearDown(self) -> None:
        self.temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
