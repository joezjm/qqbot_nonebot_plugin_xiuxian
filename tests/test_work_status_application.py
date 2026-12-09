from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

from nonebot_plugin_xiuxian_2.features.work.status_application import WorkStatusApplication
from nonebot_plugin_xiuxian_2.features.work.refresh_repository import WorkRefreshResult
from nonebot_plugin_xiuxian_2.features.work.status_repository import WorkStatusState
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


class WorkStatusApplicationTests(unittest.TestCase):
    @staticmethod
    def _database(path: Path, *, offer: dict | None = None, cooldown: tuple | None = None):
        with db_backend.transaction(path) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.execute(
                "SELECT 1"
            )
            if cooldown is not None:
                conn.execute("INSERT INTO user_cd VALUES(?,?,?,?)", cooldown)
            if offer is not None:
                conn.execute(
                    "INSERT INTO work_offer_snapshots VALUES(?,?,?)",
                    ("u", json.dumps(offer, ensure_ascii=False), "updated"),
                )


    def test_expiration_cas_missing_preserves_expired_status_contract(self):
        offer = {
            "tasks": {"SQL task": {"time": 5}},
            "status": 1,
            "refresh_time": "2026-10-08 09:00:00",
        }

        class Repository:
            def get_state(self, user_id):
                return WorkStatusState(offer=offer, has_sql_offer=True)

            def mark_offer_expired(self, user_id, expected_offer, updated_at):
                return WorkRefreshResult("missing")

        writer = Mock()
        app = WorkStatusApplication(
            "unused.db", repository=Repository(), legacy_projection_writer=writer
        )

        status, current = app.get_user_work_status(
            "u", now=datetime(2026, 10, 8, 10, 0, 0)
        )

        self.assertEqual((status, current["status"]), (4, 0))
        writer.assert_called_once_with("u", current)

    def test_expiration_cas_conflict_projects_the_new_current_offer(self):
        stale = {
            "tasks": {"Old task": {"time": 5}},
            "status": 1,
            "refresh_time": "2026-10-08 09:00:00",
        }
        current = {
            "tasks": {"New task": {"time": 8}},
            "status": 1,
            "refresh_time": "2026-10-08 09:59:00",
        }

        class Repository:
            def get_state(self, user_id):
                return WorkStatusState(offer=stale, has_sql_offer=True)

            def mark_offer_expired(self, user_id, expected_offer, updated_at):
                return WorkRefreshResult("state_changed", offer=current)

        writer = Mock()
        app = WorkStatusApplication(
            "unused.db", repository=Repository(), legacy_projection_writer=writer
        )

        status, result = app.get_user_work_status(
            "u", now=datetime(2026, 10, 8, 10, 0, 0)
        )

        self.assertEqual((status, result), (3, current))
        writer.assert_called_once_with("u", current)


if __name__ == "__main__":
    unittest.main()
