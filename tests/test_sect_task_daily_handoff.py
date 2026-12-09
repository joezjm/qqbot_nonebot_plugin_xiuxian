"""Daily task handoffs must commit verified state and durable receipts together."""
from tests import mysql_client
import asyncio
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest
import nonebot
from nonebot.exception import FinishedException, ProcessException
from nonebot_plugin_xiuxian_2.core.errors import DomainError

from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.migrations import (
    apply_sect_task_state, apply_sect_task_claim_operations,
    apply_sect_task_settlement_operations, apply_sect_task_weekly_event_status,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

nonebot.init()

DAY = '2026-11-18'
TASK = {'type': 2, 'cost': 150, 'give': 0.01, 'sect': 25, 'desc': 'isolated task'}


@pytest.fixture
def state(tmp_path):
    database = tmp_path / 'tasks.db'
    with DatabaseUnitOfWork(database) as uow:
        apply_sect_task_state(uow)
        apply_sect_task_claim_operations(uow)
        apply_sect_task_settlement_operations(uow)
        apply_sect_task_weekly_event_status(uow)
        uow.execute("SELECT 1"
)
        uow.execute("INSERT INTO user_xiuxian VALUES('user',1,1000,500,2000,0,20)")
        uow.execute("SELECT 1"
)
        uow.execute('INSERT INTO sects VALUES(1,50,100,200)')
        uow.execute('CREATE TABLE isolated_effect(value TEXT)')
    clock = SimpleNamespace(now=lambda: datetime(2026, 11, 18, 12, tzinfo=timezone.utc))
    app = SectApplication(database, clock=clock)
    return SimpleNamespace(database=database, app=app, clock=clock)


def snapshot(state):
    with DatabaseUnitOfWork(state.database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in
                     ('user_xiuxian', 'sects', 'sect_task_state', 'sect_task_claim_operations',
                      'sect_task_settlement_operations', 'isolated_effect'))


def accept(state):
    assert state.app.claim_task('initial', 'user', 1, {'old': TASK}, 3).applied


def fault(state, table, verb, action, rewrite):
    body = ('SELECT RAISE(IGNORE);' if action == 'ignore' else
            "SELECT RAISE(ABORT,'isolated task abort');" if action == 'abort' else rewrite)
    timing = 'BEFORE' if action in {'ignore', 'abort'} else 'AFTER'
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute(f'CREATE TRIGGER refuse_task {timing} {verb} ON {table} '
                    "BEGIN INSERT INTO isolated_effect VALUES('effect'); " + body + ' END')


@pytest.mark.parametrize('name,inner', [('sect_task_', '_claim_sect_task'),
                                     ('sect_task_refresh_', '_refresh_sect_task'),
                                     ('sect_task_complete_', '_complete_sect_task')])
@pytest.mark.parametrize('error', [DomainError('sect_task_data_invalid', 'private sql'), RuntimeError('private sql')])
def test_real_handlers_keep_known_unknown_and_failed_delivery_contract(name, inner, error):
    from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as module
    event = SimpleNamespace(get_user_id=lambda: 'user')
    send = AsyncMock()
    with patch.object(module, inner, AsyncMock(side_effect=error)), patch.object(module, 'handle_send', send):
        asyncio.run(getattr(module, name)(None, event))
    reply = send.call_args.args[2]
    assert 'private sql' not in reply
    assert ('任务内容损坏' in reply) if isinstance(error, DomainError) else ('定位号' in reply)
    failure = RuntimeError('isolated delivery failed')
    with patch.object(module, inner, AsyncMock(side_effect=error)), patch.object(module, 'handle_send', AsyncMock(side_effect=failure)):
        with pytest.raises(RuntimeError) as caught:
            asyncio.run(getattr(module, name)(None, event))
    assert caught.value is failure


@pytest.mark.parametrize('flow', [FinishedException(), ProcessException()])
def test_task_normal_flow_passes_through(flow):
    from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as module
    for name, inner in (('sect_task_', '_claim_sect_task'), ('sect_task_refresh_', '_refresh_sect_task'),
                        ('sect_task_complete_', '_complete_sect_task')):
        with patch.object(module, inner, AsyncMock(side_effect=flow)), patch.object(module, 'handle_send', AsyncMock()) as send:
            with pytest.raises(type(flow)) as caught:
                asyncio.run(getattr(module, name)(None, None))
        assert caught.value is flow and not send.called
