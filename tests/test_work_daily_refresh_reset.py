from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.work.maintenance_application import (
    WorkDailyRefreshResetApplication,
)
from nonebot_plugin_xiuxian_2.features.work.migrations import apply_work_daily_refresh_reset
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.work.transaction_service import (
    WorkDailyRefreshResetService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_work_daily_refresh_reset import (
    WorkDailyRefreshResetService as LegacyWorkDailyRefreshResetService,
)
from tests.test_db_backend import db_backend


class WorkDailyRefreshResetTests(unittest.TestCase):


    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "work.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"
            )
            conn.executemany(
                "INSERT INTO user_xiuxian VALUES(%s,%s)",
                (("u1", 0), ("u2", 2), ("u3", 5)),
            )
        with DatabaseUnitOfWork(self.database) as uow:
            apply_work_daily_refresh_reset(uow)
        self.service = WorkDailyRefreshResetApplication(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def reset(self, business_date="2026-07-14", count=5, chunk_size=500):
        return self.service.reset(
            business_date,
            count,
            chunk_size=chunk_size,
            updated_at=f"{business_date} 08:00:30",
        )

    def users(self):
        with db_backend.connection(self.database) as conn:
            return {
                str(row[0]): int(row[1])
                for row in conn.execute(
                    "SELECT user_id,work_num FROM user_xiuxian ORDER BY user_id"
                ).fetchall()
            }

    def targets(self, business_date="2026-07-14"):
        with db_backend.connection(self.database) as conn:
            return [
                (str(row[0]), str(row[1]), row[2], row[3])
                for row in conn.execute(
                    "SELECT user_id,status,previous_count,final_count "
                    "FROM work_daily_refresh_reset_targets WHERE business_date=%s "
                    "ORDER BY user_id",
                    (business_date,),
                ).fetchall()
            ]


if __name__ == "__main__":
    unittest.main()
