from __future__ import annotations
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from tests import mysql_client
from types import SimpleNamespace
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.base.application import BaseApplication
from nonebot_plugin_xiuxian_2.features.base.breakthrough_repository import BaseDirectBreakthroughSqlRepository
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_direct_breakthrough_operations
class BaseDirectBreakthroughRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.db"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            pass
            uow.execute(
                "INSERT INTO user_xiuxian VALUES(?,?,?,?,?,?,?,?,?)",
                ("user-1", "筑基境初期", 10000, 5000, 10000, 1000, 10000, 5, None),
            )
            apply_base_direct_breakthrough_operations(uow)
        self.repository = BaseDirectBreakthroughSqlRepository(self.database)
        self.occurred_at = datetime(2026, 10, 2, 12, 0, 0)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def row(self):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return uow.query_one(
                "SELECT level,exp,hp,mp,atk,power,level_up_rate,level_up_cd "
                "FROM user_xiuxian WHERE user_id=?",
                ("user-1",),
            )
if __name__ == "__main__":
    unittest.main()