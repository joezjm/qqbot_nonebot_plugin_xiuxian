from __future__ import annotations

import tempfile
import unittest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.dufang.application import DufangApplication
from nonebot_plugin_xiuxian_2.features.dufang.migrations import (
    apply_dufang_bet_payout,
    apply_dufang_player_receipts,
    apply_dufang_resolution,
    apply_dufang_share_player,
)


WIN_PLAN = {
    "entity": {"name": "sealed", "desc": "sealed"},
    "process": "open",
    "result_type": "success",
    "event": {"title": "found", "desc": "found", "outcome": "win"},
    "payout_outcome": "win",
    "gain": 50,
    "requested_loss": 0,
    "sharing": None,
}


def prepare_dufang_databases(game: str, player: str) -> None:
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1")
        uow.execute("INSERT INTO user_xiuxian VALUES('u',100)")
        OperationLedger().ensure_schema(uow)
        apply_dufang_bet_payout(uow)
        apply_dufang_resolution(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_dufang_share_player(uow)
        apply_dufang_player_receipts(uow)


class DufangApplicationTest(unittest.TestCase):
    def test_execute_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = f"{directory}/game.db"
            with DatabaseUnitOfWork(database) as uow:
                apply_platform_schema(uow)
            app = DufangApplication(database)
            first = app.execute(operation_id="op-1", user_id="u")
            second = app.execute(operation_id="op-1", user_id="u")
            self.assertEqual(first.operation_id, second.operation_id)
            self.assertTrue(second.replayed)


if __name__ == "__main__":
    unittest.main()
