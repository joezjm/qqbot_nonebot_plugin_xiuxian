from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from flask import Flask

from nonebot_plugin_xiuxian_2.adapters.web.blueprints.backups import create_blueprint
from nonebot_plugin_xiuxian_2.infrastructure.database import BackupService, DatabaseCatalog
from nonebot_plugin_xiuxian_2.infrastructure.database.backup_capacity import (
    BackupCapacityError,
    InsufficientBackupSpace,
    MINIMUM_BACKUP_RESERVE_BYTES,
    backup_reserve_bytes,
)


class BackupCapacityTests(unittest.TestCase):
    @staticmethod
    def _catalog(root: Path) -> DatabaseCatalog:
        return DatabaseCatalog.from_paths({key: root / f"{key}.db" for key in DatabaseCatalog.KEYS})

    @staticmethod
    def _database(path: Path, value: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with mysql_client.connect(path) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS sample(value TEXT)")
            connection.execute("DELETE FROM sample")
            connection.execute("INSERT INTO sample(value) VALUES(?)", (value,))

    @staticmethod
    def _read_value(path: Path) -> str:
        with mysql_client.connect(path) as connection:
            return str(connection.execute("SELECT value FROM sample").fetchone()[0])

    def test_reserve_has_floor_and_scales_with_backup_size(self) -> None:
        self.assertEqual(backup_reserve_bytes(1), MINIMUM_BACKUP_RESERVE_BYTES)
        self.assertEqual(backup_reserve_bytes(1024**3), (1024**3 + 9) // 10)


if __name__ == "__main__":
    unittest.main()
