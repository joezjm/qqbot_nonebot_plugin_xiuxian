import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_stone_adjustment
from nonebot_plugin_xiuxian_2.features.admin_asset.stone_repository import AdminStoneSqlRepository
from tests.test_db_backend import db_backend


class AdminStoneRepositoryTests(unittest.TestCase):
    def _database(self, directory: str) -> Path:
        db = Path(directory) / "game.db"
        with db_backend.transaction(db) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',100)")
        from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

        with DatabaseUnitOfWork(db) as uow:
            apply_admin_stone_adjustment(uow)
        return db


