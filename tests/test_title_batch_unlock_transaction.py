import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.title.title_transaction_service import TitleTransactionService
from nonebot_plugin_xiuxian_2.features.title.migrations import apply_title_schema
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


def test_title_unlock_batch_uses_feature_application():
    source = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/title/title_data.py'
    text = source.read_text(encoding="utf-8")
    assert "title_application.execute(" in text
    assert "_title_transaction_service().unlock_batch(" not in text
from tests.test_db_backend import db_backend


class TitleBatchUnlockTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "player.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO title VALUES('u',%s,'1')", (json.dumps(["1"]),))
        with DatabaseUnitOfWork(self.db) as uow:
            apply_platform_schema(uow)
            apply_title_schema(uow)
        self.service = TitleTransactionService(self.db)

    def tearDown(self):
        self.temp.cleanup()


