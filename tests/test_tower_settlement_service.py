import json
import importlib
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.tower.transaction_service import TowerSettlementService
from tests.test_db_backend import db_backend


def test_tower_facade_does_not_construct_legacy_settlement_service():
    tower = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.tower.presentation.tower_commands"
    )
    assert not hasattr(tower, "_tower_settlement_service_instance")


def test_tower_challenge_replay_uses_lazy_settlement_reader():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/tower/presentation/tower_commands.py'
    ).read_text(encoding="utf-8")
    battle_source = Path(
        'nonebot_plugin_xiuxian_2/features/tower/presentation/tower_battle.py'
    ).read_text(encoding="utf-8")
    assert "_tower_settlement_service_instance" not in source
    assert "def _tower_settlement_service(" not in source
    assert source.count("tower_application.settlement_result(operation_id=operation_id)") == 2
    assert "_tower_settlement_service().get_result(" not in source
    assert "TowerSettlementService" not in source
    assert "tower_application.settle(" in battle_source
    assert "tower_application.settlement_result(" in battle_source


def test_tower_battle_defers_sql_manager_construction():
    battle_source = Path(
        'nonebot_plugin_xiuxian_2/features/tower/presentation/tower_battle.py'
    ).read_text(encoding="utf-8")
    assert "_sql_message_instance = None" in battle_source
    assert "def _sql_message(" in battle_source
    assert "_sql_message().get_user_info_with_id(" in battle_source
    assert "sql_message = XiuxianDateManage()" not in battle_source


class TowerSettlementServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game_database, self.player_database = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game_database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s, %s, %s, %s, %s, %s)", ("user", 10, 100, 50, 80, 12))
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player_database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO tower VALUES (%s, %s, %s, %s, %s)", ("user", 9, 9, 50, "{}"))
        self.service = TowerSettlementService(self.game_database, self.player_database)
        self.expected = {"current_floor": 9, "max_floor": 9, "score": 50}

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def settle(self, operation_id="settlement", **overrides):
        values = dict(expected=self.expected, floor=10, score=8, stone=20, exp=30, items=[{"id": 1, "name": "item", "type": "type", "amount": 1}], max_goods=99)
        values.update(overrides)
        extras = {key: values[key] for key in ("expected_player", "final_hp", "final_mp", "stamina_cost", "challenge_succeeded") if key in values}
        return self.service.settle(operation_id, "user", values["expected"], values["floor"], values["score"], values["stone"], values["exp"], values["items"], values["max_goods"], **extras)

    def state(self):
        with db_backend.connection(self.player_database) as conn:
            tower = conn.execute("SELECT current_floor, max_floor, score FROM tower WHERE user_id=%s", ("user",)).fetchone()
        with db_backend.connection(self.game_database) as conn:
            user = conn.execute("SELECT stone, exp, hp, mp, user_stamina FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()
            item = conn.execute("SELECT goods_num, bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("user", 1)).fetchone()
        return tuple(map(int, tower)), tuple(map(int, user)), tuple(map(int, item)) if item else None


if __name__ == "__main__":
    unittest.main()
