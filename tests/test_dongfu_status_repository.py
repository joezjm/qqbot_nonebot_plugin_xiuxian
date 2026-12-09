from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.map.migrations import apply_map_dongfu_status_schema
from nonebot_plugin_xiuxian_2.features.dongfu.status_repository import DongfuStatusSqlQueryRepository


class DongfuStatusQueryRepositoryTests(unittest.TestCase):

    def test_missing_database_or_table_is_fail_closed_without_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "missing.db"
            repository = DongfuStatusSqlQueryRepository(database)
            self.assertIsNone(repository.get("u"))
            self.assertFalse(database.exists())

            database.touch()
            self.assertIsNone(repository.get("u"))
            with DatabaseUnitOfWork(database, read_only=True) as uow:
                self.assertIsNone(
                    uow.query_one(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dongfu_status'"
                    )
                )


if __name__ == "__main__":
    unittest.main()
