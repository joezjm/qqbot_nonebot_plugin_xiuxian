from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from nonebot_plugin_xiuxian_2.features.auction.application import AuctionBidApplication
from nonebot_plugin_xiuxian_2.compatibility.auction_bid_effects import LegacyAuctionBidEffects, log_auction_bid_once
from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import OperationLedger, ReconcileService
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


class FakeRepository:
    def __init__(self, result=None, error=None):
        self.result = result or SimpleNamespace(status="bid", bid_price=300, debit=100, refunded_bidder="old", refunded_amount=200)
        self.error = error

    def place_auction_bid(self, *args):
        if self.error:
            raise self.error
        return self.result


class FakeEffects:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def on_bid(self, **kwargs):
        if self.error:
            raise self.error
        self.calls.append(kwargs)


class AuctionApplicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.db"
        with DatabaseUnitOfWork(self.db) as uow:
            apply_platform_schema(uow)

    def tearDown(self):
        self.temp.cleanup()

    def request(self, app, operation_id="op"):
        return app.place_bid(operation_id=operation_id, auction_id="a", bidder_id="u", bid_price=300, expected_price=200, expected_bids={"old": 200}, bid_time=1)


    def test_legacy_effect_adapter_replay_is_idempotent_at_log_sink(self):
        players_dir = Path(self.temp.name) / "players"
        effects = LegacyAuctionBidEffects(
            self.db,
            log_writer=lambda **kwargs: log_auction_bid_once(**kwargs, players_dir=players_dir),
        )
        kwargs = {
            "operation_id": "op",
            "auction_id": "a",
            "bidder_id": "u",
            "item_name": "item",
            "bid_price": 300,
            "occurred_at": "2026-09-24T00:00:00+00:00",
        }
        # Avoid requiring the player statistics migration for this adapter
        # delegation test; the repository behavior has its own coverage.
        effects.statistics = type("Stats", (), {"record_bid": lambda *_args, **_kwargs: True})()
        effects.on_bid(**kwargs, replayed=False)
        effects.on_bid(**kwargs, replayed=True)
        log_file = players_dir / "u" / "logs" / "260924.log"
        records = __import__("json").loads(log_file.read_text(encoding="utf-8"))
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event_id"], "auction.bid:op")


if __name__ == "__main__":
    unittest.main()
