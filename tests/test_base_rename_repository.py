import tempfile
import unittest
from pathlib import Path
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_player_rename_operations
from nonebot_plugin_xiuxian_2.features.base.rename_repository import BaseRenameSqlRepository
from tests.test_db_backend import db_backend
class BaseRenameRepositoryTests(unittest.TestCase):
    @staticmethod
    def _create_player_tables(database: Path) -> None:
        with db_backend.transaction(database) as conn:
            pass
            conn.execute("INSERT INTO user_xiuxian VALUES('u','旧名','旧根',100)")
            pass
            conn.execute("INSERT INTO back VALUES('u',20011,1,1)")
    @staticmethod
    def _apply_migration(database: Path) -> None:
        with DatabaseUnitOfWork(database, immediate=True) as uow:
            apply_base_player_rename_operations(uow)