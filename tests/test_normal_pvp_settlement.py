from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import (
    NormalPvpSettlementService,
)
from tests.test_db_backend import db_backend


def test_buff_facade_uses_feature_owned_pvp_repository():
    buff = importlib.import_module("nonebot_plugin_xiuxian_2.features.buff.presentation.buff_commands")
    assert "NormalPvpSettlementService" not in Path(
        'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
    ).read_text(encoding="utf-8")
    assert hasattr(buff.buff_application, "pvp_replay")


def test_buff_pvp_handler_uses_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def qc_"):source.index("async def reset_exp_")]
    assert "buff_application.pvp_replay(" in handler
    assert "calculate_battle(" in handler
    assert "buff_application.pvp_settle(" in handler
    assert "get_player_attributes(" in handler
    assert "get_user_real_info(" not in handler
    assert "NormalPvpSqlRepository" in Path(
        "nonebot_plugin_xiuxian_2/features/buff/pvp_repository.py"
    ).read_text(encoding="utf-8")
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "normal_pvp_settlement_service.settle(" not in handler


class NormalPvpSettlementTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_db, self.player_db = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game_db) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,%s)",
                [("challenger", 100, 80, 3, 500), ("opponent", 120, 90, 4, 600)],
            )
        self.service = NormalPvpSettlementService(self.game_db, self.player_db)

    def tearDown(self):
        self.temp_dir.cleanup()

    def settle(self, operation_id="pvp-op", **changes):
        request = {
            "expected_challenger_hp": 100,
            "expected_challenger_mp": 80,
            "expected_challenger_stamina": 3,
            "expected_challenger_exp": 500,
            "expected_opponent_hp": 120,
            "expected_opponent_mp": 90,
            "expected_opponent_stamina": 4,
            "expected_opponent_exp": 600,
            "challenger_final_hp": 55,
            "challenger_final_mp": 30,
            "opponent_final_hp": 70,
            "opponent_final_mp": 40,
            "winner_id": "challenger",
            "winner_name": "challenger-name",
            "battle_messages": ["battle finished"],
        }
        request.update(changes)
        return self.service.settle(operation_id, "challenger", "opponent", **request)

    def player_state(self):
        with db_backend.connection(self.game_db) as conn:
            return conn.execute(
                "SELECT user_id,hp,mp,user_stamina,exp FROM user_xiuxian ORDER BY user_id"
            ).fetchall()


if __name__ == "__main__":
    unittest.main()
