from tests import mysql_client
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.migrations import (
    apply_sect_task_settlement_operations,
    apply_sect_task_weekly_event_status,
)
from nonebot_plugin_xiuxian_2.features.sect.task_settlement_repository import SectTaskSettlementSqlRepository


class _Clock:
    def now(self):
        return datetime(2026, 9, 27, 12, 13, 14)


def _prepare_database(database: Path, *, apply_migration: bool = True) -> None:
    with DatabaseUnitOfWork(database, immediate=True) as uow:
        uow.execute(
            "SELECT 1"

        )
        uow.execute("INSERT INTO user_xiuxian VALUES('user',1,1000,500,2000,0,20)")
        uow.execute(
            "SELECT 1"

        )
        uow.execute("INSERT INTO sects VALUES(1,50,100,200)")
        uow.execute(
            "SELECT 1"


        )
        uow.execute(
            "INSERT INTO sect_task_state VALUES('user',1,'trial','{}','p','accepted',0,1,'now',NULL)"
        )
        if apply_migration:
            apply_sect_task_settlement_operations(uow)
            apply_sect_task_weekly_event_status(uow)


class SectTaskSettlementRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "sect.db"
        _prepare_database(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def row(self, sql, params=()):
        with DatabaseUnitOfWork(self.database, read_only=True) as uow:
            row = uow.query_one(sql, params)
            return tuple(row.values()) if row is not None else None


