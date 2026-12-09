"""Daily sect resets must verify every write before committing the whole day."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import nonebot
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.daily_maintenance_repository import SectDailyMaintenanceSqlRepository
from nonebot_plugin_xiuxian_2.features.sect.migrations import apply_sect_operations
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

nonebot.init()

from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as sect
from nonebot_plugin_xiuxian_2.features.scheduler.presentation import scheduler_commands as scheduled
from tests.test_scheduled_job_failure_visibility import _execute_job

DAY = '2026-11-18'
COSTS = {1: 200, 2: 600}


@pytest.fixture
def state(tmp_path):
    database = tmp_path / 'daily.db'
    with DatabaseUnitOfWork(database) as uow:
        apply_sect_operations(uow)
        uow.execute('DROP TRIGGER refuse_daily')
        uow.execute("INSERT INTO user_xiuxian VALUES('first',3,1),('second',5,1)")
        uow.execute("SELECT 1"
)
        for row in ((1, 'charged', 'owner1', 2, 700), (2, 'downgraded', 'owner2', 2, 500),
                    (3, 'disabled', 'owner3', 1, 100), (4, 'no_room', 'owner4', 0, 900),
                    (5, 'inactive', None, 2, 900), (6, 'level_unsupported', 'owner6', 9, 100)):
            uow.execute('INSERT INTO sects VALUES(?,?,?,?,?)', row)
        uow.execute('DROP TRIGGER refuse_daily')
    app = SectApplication(database)
    clock = SimpleNamespace(moment=datetime(2026, 11, 17, 16, 1, tzinfo=timezone.utc))
    clock.now = lambda: clock.moment
    config = {'宗门丹房参数': {'elixir_room_level': {str(k): {'level_up_cost': {'建设度': v}} for k, v in COSTS.items()}}}
    with patch.object(sect, 'sect_application', app), patch.object(sect, 'runtime_clock', clock), \
            patch.object(sect, 'config', config):
        yield SimpleNamespace(database=database, app=app, clock=clock)


def snapshot(state):
    with DatabaseUnitOfWork(state.database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in
                     ('user_xiuxian', 'sects', 'sect_daily_reset_operations', 'user_cd'))


def install_fault(state, step, action):
    table, verb, condition, mutation = {
        'user': ('user_xiuxian', 'UPDATE', "WHEN NEW.user_id='second'", "UPDATE user_xiuxian SET sect_task=9 WHERE user_id='second';"),
        'material': ('sects', 'UPDATE', 'WHEN NEW.sect_id=1', 'UPDATE sects SET sect_materials=999 WHERE sect_id=1;'),
        'level': ('sects', 'UPDATE', 'WHEN NEW.sect_id=2', 'UPDATE sects SET elixir_room_level=2 WHERE sect_id=2;'),
        'receipt': ('sect_daily_reset_operations', 'INSERT', '', 'UPDATE sect_daily_reset_operations SET user_count=999;'),
    }[step]
    if action == 'late_rewrite':
        table, verb, condition = 'sect_daily_reset_operations', 'INSERT', ''
    statement = ('SELECT RAISE(IGNORE);' if action == 'ignore' else
                 "SELECT RAISE(ABORT,'isolated sect daily abort');" if action == 'abort' else mutation)
    timing = 'BEFORE' if action in {'ignore', 'abort'} else 'AFTER'
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute(f'CREATE TRIGGER refuse_daily {timing} {verb} ON {table} {condition} '
                    "BEGIN INSERT INTO user_cd VALUES('side-effect','test'); " + statement + ' END')


