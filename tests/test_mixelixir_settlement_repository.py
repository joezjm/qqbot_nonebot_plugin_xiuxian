import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.mixelixir.settlement_repository import MixelixirSettlementSqlRepository
from nonebot_plugin_xiuxian_2.features.mixelixir.migrations import apply_mixelixir_operations
from tests.test_db_backend import db_backend


class MixelixirSettlementRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u',0)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES('u',1,'主药','药材',5,0)")
        with DatabaseUnitOfWork(self.db, immediate=True) as uow:
            apply_mixelixir_operations(uow)

    def tearDown(self):
        self.temp.cleanup()

