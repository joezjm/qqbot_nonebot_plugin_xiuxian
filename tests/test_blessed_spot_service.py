from __future__ import annotations
import tempfile
import unittest
import importlib
from pathlib import Path
import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.buff.transaction_service import BlessedSpotService
from tests.test_db_backend import db_backend
def test_buff_facade_defers_blessed_spot_service_construction():
    buff = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.buff.presentation.buff_commands"
    )
    assert buff._blessed_spot_service_instance is None
def test_blessed_spot_handlers_use_lazy_dual_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/buff/presentation/buff_commands.py'
    ).read_text(encoding="utf-8")
    assert "_blessed_spot_service_instance = None" in source
    assert "def _blessed_spot_service(" in source
    assert "get_paths().game_db, get_paths().player_db" in source
    assert "buff_application.open(" in source
    assert "_blessed_spot_service().open(" not in source
    assert "buff_application.upgrade_field(" in source
    assert "_blessed_spot_service().upgrade_field(" not in source
    assert "buff_application.rename(" in source
    assert "_blessed_spot_service().rename(" not in source
    assert "blessed_spot_service.open(" not in source
    assert "blessed_spot_service.upgrade_field(" not in source
    assert "blessed_spot_service.rename(" not in source
class BlessedSpotServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s)", ("u", 500, 0, ""))
        self.service = BlessedSpotService(self.game, self.player)
    def tearDown(self):
        self.tmp.cleanup()
    def state(self):
        with db_backend.connection(self.game) as conn:
            user = tuple(conn.execute("SELECT stone,blessed_spot_flag,blessed_spot_name FROM user_xiuxian WHERE user_id=%s", ("u",)).fetchone())
        with db_backend.connection(self.player) as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=%s",
                ("mix_elixir_info",),
            ).fetchone()
            row = conn.execute(
                'SELECT "收取时间","灵田数量","炼丹记录" FROM mix_elixir_info WHERE user_id=%s',
                ("u",),
            ).fetchone() if exists else None
        return user, tuple(row) if row else None
if __name__ == "__main__":
    unittest.main()