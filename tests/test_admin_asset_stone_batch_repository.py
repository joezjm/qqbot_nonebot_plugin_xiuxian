from tests import mysql_client
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.admin_asset.migrations import apply_admin_stone_batch
from nonebot_plugin_xiuxian_2.features.admin_asset.stone_batch_repository import AdminStoneBatchSqlRepository


class AdminStoneBatchRepositoryTests(unittest.TestCase):
    def _database(self, directory: str, users=(('a', 2), ('b', 10), ('c', None))) -> Path:
        database = Path(directory) / "game.db"
        with DatabaseUnitOfWork(database) as uow:
            uow.executemany(
                "INSERT INTO user_xiuxian(user_id,stone) VALUES(?,?)", users
            )
            apply_admin_stone_batch(uow)
        return database


if __name__ == "__main__":
    unittest.main()
