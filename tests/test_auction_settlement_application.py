from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.features.auction.settlement import AuctionSettlementApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OutboxStore, ReconcileService
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


class _Repository:
    def __init__(self, status="settled", results=None):
        self.status = status
        self.results = results or [{"auction_id": "a-1"}]
        self.calls = 0

    def settle_active(self, operation_id, *, end_time, fee_rate, item_types):
        self.calls += 1
        return {"status": self.status, "results": self.results}


class _Effects:
    def __init__(self, *, fail_once=False):
        self.fail_once = fail_once
        self.calls = []
        self.attempts = 0

    def on_settlement(self, **event):
        self.attempts += 1
        if self.fail_once:
            self.fail_once = False
            raise RuntimeError("temporary projection failure")
        self.calls.append(event)


class AuctionSettlementApplicationTests(unittest.TestCase):

    def test_business_rejection_is_stable(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = _Repository("inventory_full")
            database = Path(directory) / "game.db"
            with DatabaseUnitOfWork(database) as uow:
                apply_platform_schema(uow)
            app = AuctionSettlementApplication(database, repository=repo)
            result = app.settle_active(operation_id="op-2", end_time=100.0, fee_rate=0.1)
            replay = app.settle_active(operation_id="op-2", end_time=100.0, fee_rate=0.1)
            self.assertFalse(result.ok)
            self.assertEqual(result.code, "inventory_full")
            self.assertEqual(replay.code, "inventory_full")
            self.assertEqual(repo.calls, 1)

    def test_invalid_parameters_are_rejected_before_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = _Repository()
            app = AuctionSettlementApplication(Path(directory) / "game.db", repository=repo)
            with self.assertRaises(Exception):
                app.settle_active(operation_id="", end_time=100.0, fee_rate=0.1)
            self.assertEqual(repo.calls, 0)


if __name__ == "__main__":
    unittest.main()
