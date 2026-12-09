from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.interactive.application import InteractiveApplication
from nonebot_plugin_xiuxian_2.features.interactive.migrations import apply_interactive
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger


class InteractiveApplicationTest(unittest.TestCase):
    @staticmethod
    def _database(directory: str) -> Path:
        database = Path(directory) / "game.db"
        with DatabaseUnitOfWork(database) as uow:
            apply_interactive(uow)
            OperationLedger().ensure_schema(uow)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES ('u', 100000, '练气境初期', 500)")
        return database


if __name__ == "__main__":
    unittest.main()
