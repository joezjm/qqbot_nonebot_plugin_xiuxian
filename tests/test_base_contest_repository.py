from __future__ import annotations
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.base.contest_repository import BaseStoneContestSqlRepository
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_stone_contest_operations
class BaseStoneContestRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "game.sqlite3"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            uow.execute("INSERT INTO user_xiuxian VALUES('payer',100)")
            uow.execute("INSERT INTO user_xiuxian VALUES('receiver',10)")
            apply_base_stone_contest_operations(uow)
        self.repository = BaseStoneContestSqlRepository(self.database)
    def tearDown(self) -> None:
        self.temp_dir.cleanup()
    def _balances(self):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            return {
                str(row["user_id"]): int(row["stone"])
                for row in uow.query_all("SELECT user_id,stone FROM user_xiuxian")
            }
if __name__ == "__main__":
    unittest.main()