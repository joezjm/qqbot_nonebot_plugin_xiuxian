from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dufang.application import DufangApplication
from nonebot_plugin_xiuxian_2.features.dufang.migrations import (
    apply_dufang_bet_payout,
    apply_dufang_player_receipts,
    apply_dufang_resolution,
    apply_dufang_share_player,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


WIN_PLAN = {
    "entity": {"name": "sealed", "desc": "sealed"},
    "process": "open",
    "result_type": "success",
    "event": {"title": "found", "desc": "found", "outcome": "win"},
    "payout_outcome": "win",
    "gain": 600,
    "requested_loss": 0,
    "sharing": None,
}


class DufangApplicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES (?, ?)", ("user", 1000))
            apply_platform_schema(uow)
            apply_dufang_bet_payout(uow)
            apply_dufang_resolution(uow)
        with DatabaseUnitOfWork(self.player) as uow:
            apply_dufang_share_player(uow)
            apply_dufang_player_receipts(uow)
        self.application = DufangApplication(self.game, self.player)

    def tearDown(self) -> None:
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
