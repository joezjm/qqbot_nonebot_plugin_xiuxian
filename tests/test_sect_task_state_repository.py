from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_task_claim_operations, apply_sect_task_state
from nonebot_plugin_xiuxian_2.features.sect.task_state_repository import SectTaskStateSqlRepository


class _Clock:
    def now(self):
        return datetime(2026, 7, 11, 8, 9, 10)


class _Random:
    def choice(self, values):
        return values[-1]


class SectTaskStateRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "sect.db"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            apply_sect_task_state(uow)
            apply_sect_task_claim_operations(uow)
            uow.execute(
                "SELECT 1"
            )
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u',7,0)")
            uow.execute("INSERT INTO sects VALUES(7)")
        self.repository = SectTaskStateSqlRepository(self.database)

    def tearDown(self):
        self.temp.cleanup()


if __name__ == "__main__":
    unittest.main()
