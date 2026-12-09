from __future__ import annotations

import tempfile
import unittest
import importlib
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import (
    MixelixirHarvestLevelUpgradeService,
)
from tests.test_db_backend import db_backend


def test_mixelixir_facade_defers_harvest_level_upgrade_service_construction():
    mixelixir = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.mixelixir.presentation.mixelixir_commands"
    )
    assert mixelixir._mixelixir_harvest_level_upgrade_service_instance is None


def test_mixelixir_harvest_level_upgrade_uses_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/mixelixir/presentation/mixelixir_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[
        source.index("@mix_elixir_sqdj_up.handle"):
        source.index("@mix_elixir_dykh_up.handle")
    ]
    assert "_mixelixir_harvest_level_upgrade_service_instance = None" in source
    assert "def _mixelixir_harvest_level_upgrade_service(" in source
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "mixelixir_application.harvest_level_upgrade(" in handler
    assert "_mixelixir_harvest_level_upgrade_service().upgrade(" not in handler
    assert "mixelixir_harvest_level_upgrade_service.upgrade(" not in handler


def test_mixelixir_facade_defers_sql_manager_construction():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/mixelixir/presentation/mixelixir_commands.py'
    ).read_text(encoding="utf-8")
    assert "_sql_message_instance = None" in source
    assert "def _sql_message(" in source
    assert "sql_message = XiuxianDateManage()" not in source
    mixelixir = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.mixelixir.presentation.mixelixir_commands"
    )
    with (
        patch.object(mixelixir, "_sql_message_instance", None),
        patch.object(mixelixir, "XiuxianDateManage") as constructor,
    ):
        constructor.assert_not_called()
        assert mixelixir._sql_message() is constructor.return_value
        assert mixelixir._sql_message() is constructor.return_value
        constructor.assert_called_once_with()


class MixelixirHarvestLevelUpgradeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("user", 5000))
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute("INSERT INTO mix_elixir_info VALUES (%s,%s,%s)", ("user", "0", "900"))
        self.service = MixelixirHarvestLevelUpgradeService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def state(self):
        with db_backend.connection(self.game) as conn:
            stone = int(conn.execute("SELECT stone FROM user_xiuxian WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            mix = conn.execute(
                f"SELECT {db_backend.quote_ident('收取等级')},{db_backend.quote_ident('炼丹经验')} "
                "FROM mix_elixir_info WHERE user_id=%s",
                ("user",),
            ).fetchone()
        return stone, int(mix[0]), int(mix[1])

    def upgrade(self, operation_id="upgrade", level=0, experience=900, stone=5000, next_level=1, cost=150):
        return self.service.upgrade(operation_id, "user", level, experience, stone, next_level, cost)


if __name__ == "__main__":
    unittest.main()
