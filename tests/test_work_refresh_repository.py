from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.work.migrations import apply_work_offer_snapshots, apply_work_refresh_operations
from nonebot_plugin_xiuxian_2.features.work.refresh_application import WorkRefreshApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class WorkRefreshRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES('u','3')")
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_cd VALUES('u',0,'0',NULL)")
        with DatabaseUnitOfWork(self.database) as uow:
            apply_work_offer_snapshots(uow)
            apply_work_refresh_operations(uow)
        self.application = WorkRefreshApplication(self.database)
        self.expected_cd = {"type": 0, "create_time": "0", "scheduled_time": None}
        self.offer = {
            "tasks": {"采药": {"rate": 80, "award": 10, "time": 5, "item_id": 0}},
            "status": 1,
            "refresh_time": "2026-09-28 10:00:00",
            "user_level": "筑基",
        }

    def tearDown(self) -> None:
        self.temp.cleanup()

    def refresh(self, operation_id: str = "refresh", **overrides):
        values = {
            "user_id": "u",
            "expected_count": 3,
            "expected_cd": self.expected_cd,
            "expected_offer": None,
            "new_offer": self.offer,
            "force": False,
        }
        values.update(overrides)
        return self.application.refresh(operation_id=operation_id, **values)


if __name__ == "__main__":
    unittest.main()
