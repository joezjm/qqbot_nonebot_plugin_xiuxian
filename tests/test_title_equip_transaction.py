import json
import importlib
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.title.title_transaction_service import TitleTransactionService
from nonebot_plugin_xiuxian_2.features.title.migrations import apply_title_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


def test_title_facade_defers_transaction_service_construction():
    title = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.title.presentation.title_commands"
    )
    assert title._title_transaction_service_instance is None


def test_title_facade_defers_sql_manager_construction():
    source = Path(
        'nonebot_plugin_xiuxian_2/features/title/presentation/title_commands.py'
    ).read_text(encoding="utf-8")
    assert "_sql_message_instance = None" in source
    assert "def _sql_message(" in source
    assert "title_grant_target_application.snapshot" in source
    assert "_sql_message().get_all_user_id(" not in source
    assert "_sql_message().get_user_info_with_id(" in source
    assert "_sql_message().get_user_info_with_name(" in source
    assert "sql_message = XiuxianDateManage()" not in source


def test_title_equip_replay_uses_feature_application():
    source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/title/presentation/title_commands.py'
    handler = source.read_text(encoding="utf-8").split("@title_equip_cmd.handle", 1)[1].split("@title_unequip_cmd.handle", 1)[0]
    assert "title_application.get_result(" in handler
    assert "_title_transaction_service().get_result(" not in handler


class TitleEquipTransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "player.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO title VALUES(%s,%s,%s)", ("u", json.dumps(["1", "2"]), "1"))
        with DatabaseUnitOfWork(self.db) as uow:
            apply_platform_schema(uow)
            apply_title_schema(uow)
        self.service = TitleTransactionService(self.db)

    def tearDown(self):
        self.temp.cleanup()


