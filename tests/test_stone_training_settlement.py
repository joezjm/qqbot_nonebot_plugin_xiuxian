from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import StoneTrainingSettlementService
from tests.test_db_backend import db_backend


def test_buff_facade_defers_stone_training_settlement_service_construction():
    buff = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.buff.presentation.buff_commands"
    )
    assert buff._stone_training_settlement_service_instance is None


def test_buff_stone_training_handler_uses_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def stone_exp_"):source.index("async def mind_state_")]
    assert "buff_application.stone_training(" in handler
    assert "_stone_training_settlement_service_instance = None" in source
    assert "def _stone_training_settlement_service(" in source
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "stone_training_settlement_service.settle(" not in handler
    stone_handler = handler[:handler.index("@in_closing.handle")]
    assert "user_mes = user_info" in stone_handler
    assert "get_user_info_with_id(" not in stone_handler


class StoneTrainingSettlementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',100,1000,1)")
        self.service = StoneTrainingSettlementService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def call(self, operation="op", requested=500, expected_exp=100, expected_stone=1000, cap=130):
        return self.service.settle(operation, "u", requested_stone=requested, expected_exp=expected_exp,
                                   expected_stone=expected_stone, exp_cap=cap, power_multiplier=2)


if __name__ == "__main__":
    unittest.main()
