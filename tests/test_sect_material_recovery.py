"""Scheduled material grants must persist before the scheduler reports success."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import nonebot
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.scheduled_material_repository import SectScheduledMaterialSqlRepository
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_scheduled_materials
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as sect
from tests.test_scheduled_job_failure_visibility import _execute_job


@pytest.fixture
def state(tmp_path):
    database = tmp_path / 'materials.db'
    with DatabaseUnitOfWork(database) as uow:
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO sects VALUES(1,'owner',120,50,1,0)")
        uow.execute('DROP TRIGGER refuse_materials')
        uow.execute("INSERT INTO user_xiuxian VALUES('owner',1,300)")
        apply_sect_scheduled_materials(uow)
    app = SectApplication(database)
    clock = SimpleNamespace(now=lambda: datetime(2026, 11, 17, 16, 1, tzinfo=timezone.utc))
    with patch.object(sect, 'sect_application', app), patch.object(sect, 'runtime_clock', clock), \
            patch.object(sect, 'config', {'发放宗门资材': {'倍率': 2}}):
        yield SimpleNamespace(database=database, app=app, clock=clock)


def snapshot(state):
    with DatabaseUnitOfWork(state.database, read_only=True) as uow:
        return [uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in
                ('sects', 'user_xiuxian', 'sect_scheduled_material_grants')]


