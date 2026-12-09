import tempfile
import unittest
import importlib
from pathlib import Path
import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart_pk.transaction_service import ImpartExploreSettlementService
from tests.test_db_backend import db_backend


def test_impart_facade_defers_explore_settlement_service_construction():
    impart = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.impart_pk.presentation.impart_pk_commands"
    )
    assert impart._impart_explore_settlement_service_instance is None


def test_impart_explore_handler_uses_lazy_three_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def impart_pk_go_"):]
    assert "impart_pk_application.explore_settle(" in handler
    assert "_run_impart_pk_action(" not in handler
    assert "_impart_explore_settlement_service().settle(" not in handler
    assert "_impart_explore_settlement_service_instance = None" in source
    assert "def _impart_explore_settlement_service(" in source
    assert "get_paths().game_db, get_paths().impart_db, get_paths().player_db" in source
    assert "impart_explore_settlement_service.settle(" not in handler


class ImpartExploreSettlementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name)
        self.game, self.impart, self.player = root / "game.db", root / "impart.db", root / "player.db"
        with db_backend.transaction(self.impart) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO xiuxian_impart VALUES('u',300,4)")
        self.service = ImpartExploreSettlementService(self.game, self.impart, self.player)
        self.legacy = {"pk_num": 7, "impart_num": 10, "exp_used": 0, "exp_count": 0, "exp_load": 0, "exp_gain": 0}

    def tearDown(self): self.tmp.cleanup()

    def call(self, operation="explore", expected_num=10):
        return self.service.settle(operation, "u", event_type="up", expected_exp_day=300,
            expected_impart_lv=4, expected_impart_num=expected_num, time_cost=50,
            new_impart_lv=5, legacy_state=self.legacy)


