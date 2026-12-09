from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from nonebot_plugin_xiuxian_2.features.work.abort_cleanup_application import WorkAbortCleanupApplication
from nonebot_plugin_xiuxian_2.features.work.migrations import apply_work_abort_cleanup, apply_work_offer_snapshots
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class WorkAbortCleanupRepositoryTests(unittest.TestCase):
    @staticmethod
    def _seed_database(database: Path, offer: dict) -> None:
        with db_backend.transaction(database) as conn:
            conn.execute("DROP TRIGGER reject_cleanup")
            conn.execute(
                "SELECT 1"
            )
            conn.execute("INSERT INTO user_xiuxian VALUES('u',5000000)")
            conn.execute("INSERT INTO user_cd VALUES('u',2,'start','镇妖')")
        with DatabaseUnitOfWork(database) as uow:
            apply_work_offer_snapshots(uow)
            apply_work_abort_cleanup(uow)
            uow.execute(
                "INSERT INTO work_offer_snapshots VALUES(?,?,?)",
                ("u", json.dumps(offer), "old"),
            )
            uow.execute("INSERT INTO work_active_snapshots VALUES('u','{}','start')")

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.sqlite3"
        self._seed_database(self.database, self.offer)
        self.application = WorkAbortCleanupApplication(self.database)
        self.expected_cd = {"type": 2, "create_time": "start", "scheduled_time": "镇妖"}

    @property
    def offer(self):
        return {"tasks": {"镇妖": {"time": 5}}, "status": 2, "refresh_time": "old"}

    def tearDown(self) -> None:
        self.temp.cleanup()

    def cleanup(self, operation_id="cleanup", **overrides):
        values = {
            "user_id": "u",
            "reason": "active_abort",
            "expected_cd": self.expected_cd,
            "expected_offer": self.offer,
            "expected_stone": 5_000_000,
            "penalty": 4_000_000,
        }
        values.update(overrides)
        return self.application.cleanup(operation_id, **values)

    def state(self):
        with db_backend.connection(self.database) as conn:
            stone = conn.execute("SELECT stone FROM user_xiuxian WHERE user_id='u'").fetchone()[0]
            cd = conn.execute(
                "SELECT type,create_time,scheduled_time FROM user_cd WHERE user_id='u'"
            ).fetchone()
            offers = conn.execute("SELECT COUNT(*) FROM work_offer_snapshots").fetchone()[0]
            active = conn.execute("SELECT COUNT(*) FROM work_active_snapshots").fetchone()[0]
        return int(stone), tuple(cd), int(offers), int(active)


if __name__ == "__main__":
    unittest.main()
