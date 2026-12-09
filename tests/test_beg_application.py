from __future__ import annotations
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from nonebot_plugin_xiuxian_2.features.beg.application import BegApplication
from nonebot_plugin_xiuxian_2.features.beg.repository import BegRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
class BegApplicationTest(unittest.TestCase):
    @staticmethod
    def _database(directory: str) -> Path:
        database = Path(directory) / "game.db"
        with DatabaseUnitOfWork(database) as uow:
            pass
            uow.execute(
                "INSERT INTO user_xiuxian VALUES (?,?,?,?,?,?,?,?)",
                ("u", 100, "2026-09-12 08:30:00", 0, 0, None, "天灵根", "练气境初期"),
            )
            pass
            OperationLedger().ensure_schema(uow)
            BegRepository.ensure_schema(uow)
        return database
if __name__ == "__main__":
    unittest.main()