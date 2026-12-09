import json
from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.cache.shared_read_cache import process_read_cache
from nonebot_plugin_xiuxian_2.features.sect.migrations import (
    apply_sect_task_settlement_operations,
    apply_sect_task_weekly_event_status,
)
from nonebot_plugin_xiuxian_2.features.sect.weekly_progress_repository import SectWeeklyProgressSqlRepository


class SectWeeklyProgressRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "sect.db"
        with mysql_client.connect(self.database) as connection:
            connection.execute(
                "SELECT 1"


            )
            connection.execute("DROP TRIGGER ignore_weekly_goal")
            connection.executemany("INSERT INTO sects VALUES(?,?)", ((1, "青云宗"), (2, "赤霄宗")))
        with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
            apply_sect_task_settlement_operations(uow)
            apply_sect_task_weekly_event_status(uow)
        self.repository = SectWeeklyProgressSqlRepository(self.database)
        self.goals = (
            {"key": "diligence", "target": 3},
            {"key": "supply", "target": 10},
        )

    def tearDown(self):
        self.temp.cleanup()

    def add_pending_settlement(self, operation_id="task-op"):
        self.repository.ensure_goals(1, "2026-W47", self.goals, "before")
        with DatabaseUnitOfWork(str(self.database), immediate=True) as uow:
            uow.execute(
                "INSERT INTO sect_task_settlement_operations("
                "operation_id,user_id,sect_id,period,cost_type,cost,exp_reward,"
                "sect_reward,materials_reward,weekly_event_status) "
                "VALUES(?, 'u', 1, '2026-11-18', 'stone', 5, 1, 1, 10, 'pending')",
                (operation_id,),
            )

    def linked_state(self, operation_id="task-op"):
        with mysql_client.connect(self.database) as connection:
            goal = connection.execute(
                "SELECT progress,participants FROM sect_weekly_goal "
                "WHERE sect_id=1 AND week_key='2026-W47' AND goal_key='diligence'"
            ).fetchone()
            marker = connection.execute(
                "SELECT weekly_event_status FROM sect_task_settlement_operations WHERE operation_id=?",
                (operation_id,),
            ).fetchone()
            effects = connection.execute(
                "SELECT COUNT(*) FROM isolated_effect"
            ).fetchone()[0] if connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='isolated_effect'"
            ).fetchone() else 0
        return goal, marker, effects

    def record_linked_event(self, operation_id="task-op"):
        return self.repository.record_progress(
            1,
            "2026-W47",
            "u",
            1,
            ({"key": "diligence", "target": 3},),
            "now",
            settlement_operation_id=operation_id,
        )


if __name__ == "__main__":
    unittest.main()
