import tempfile
import unittest
import importlib
from pathlib import Path
import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.impart_pk.transaction_service import ImpartTrainingSettlementService
from tests.test_db_backend import db_backend


def test_impart_facade_defers_training_settlement_service_construction():
    impart = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.impart_pk.presentation.impart_pk_commands"
    )
    assert impart._impart_training_settlement_service_instance is None


def test_impart_facade_defers_sql_manager_construction():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    assert "_sql_message_instance = None" in source
    assert "def _sql_message(" in source
    assert "_sql_message().get_user_cd(" in source
    assert "_sql_message().get_user_info_with_id(" in source
    assert "update_last_check_info_time(" in source
    assert "_sql_message().update_last_check_info_time(" not in source
    assert "sql_message = XiuxianDateManage()" not in source


def test_impart_training_handler_uses_lazy_three_database_service():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/impart_pk/presentation/impart_pk_commands.py'
    ).read_text(encoding="utf-8")
    handler = source[source.index("async def impart_pk_exp_"):source.index("async def impart_pk_go_")]
    assert "impart_pk_application.training_settle(" in handler
    assert "_run_impart_pk_action(" not in handler
    assert "_impart_training_settlement_service().settle(" not in handler
    assert "_impart_training_settlement_service_instance = None" in source
    assert "def _impart_training_settlement_service(" in source
    assert "get_paths().game_db, get_paths().impart_db, get_paths().player_db" in source
    assert "impart_training_settlement_service.settle(" not in handler


class ImpartTrainingSettlementTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name)
        self.game, self.impart, self.player = root / "game.db", root / "impart.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',1000,10)")
        with db_backend.transaction(self.impart) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO xiuxian_impart VALUES('u',500,3)")
        self.service = ImpartTrainingSettlementService(self.game, self.impart, self.player)
        self.daily = {"pk_num": 7, "impart_num": 10, "exp_used": 20, "exp_count": 1, "exp_load": 10, "exp_gain": 30}

    def tearDown(self): self.tmp.cleanup()

    def call(self, operation="train", expected_exp=1000):
        return self.service.settle(operation, "u", expected_exp=expected_exp, expected_exp_day=500,
            expected_daily={k: self.daily[k] for k in ("exp_used", "exp_count", "exp_load", "exp_gain")},
            exp_cost=100, exp_gain=250, exp_load_gain=5, power=2500, legacy_state=self.daily)


