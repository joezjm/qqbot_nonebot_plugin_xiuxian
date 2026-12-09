"""Daily reset must preserve both its frozen targets and committed chunks."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

import nonebot
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from nonebot.exception import FinishedException, StopPropagation

nonebot.init()

from nonebot_plugin_xiuxian_2.features.boss.application import BossApplication
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema
from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import WorldBossDailyLimitResetSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as boss
from nonebot_plugin_xiuxian_2.features.scheduler.presentation import scheduler_commands as scheduled
from nonebot_plugin_xiuxian_2.features.admin.presentation import admin_commands as admin
from tests.test_world_boss_refresh_recovery import fire


DAY = '2026-11-18'
OPERATIONS = 'world_boss_daily_limit_reset_operations'
TARGETS = 'world_boss_daily_limit_reset_targets'


@pytest.fixture
def state(tmp_path):
    database = tmp_path / 'player.db'
    with DatabaseUnitOfWork(database) as uow:
        apply_boss_player_schema(uow)
        uow.executemany('INSERT INTO boss(user_id,boss_integral,boss_stone,boss_battle_count) VALUES(?,?,?,?)', [('u1', 12, 30, 2), ('u2', 8, 20, 1)])
        uow.execute('CREATE TABLE reset_probe(value INTEGER)')
        uow.execute('INSERT INTO reset_probe(value) VALUES(7)')
    clock = SimpleNamespace(moment=datetime(2026, 11, 17, 16, 1, 40, tzinfo=timezone.utc))
    clock.now = lambda: clock.moment
    repo = WorldBossDailyLimitResetSqlRepository(database, clock=clock)
    app = BossApplication(tmp_path / 'game.db', database, clock=clock, world_boss_repository=repo)
    with patch.object(boss, 'runtime_clock', clock), patch.object(boss, 'boss_application', app):
        yield SimpleNamespace(database=database, repo=repo, app=app, clock=clock)


def rows(state):
    with DatabaseUnitOfWork(state.database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table} ORDER BY rowid')
                     for table in ('boss', OPERATIONS, TARGETS, 'reset_probe'))


def fault(state, step, action):
    table, event = {
        'operation': (OPERATIONS, 'INSERT'), 'freeze': (TARGETS, 'INSERT'),
        'limit': ('boss', 'UPDATE'), 'target': (TARGETS, 'UPDATE'),
        'progress': (OPERATIONS, 'UPDATE'),
    }[step]
    timing = 'BEFORE' if action == 'ignore' else 'AFTER'
    mutation = 'SELECT RAISE(IGNORE);' if action == 'ignore' else {
        'operation': f'UPDATE {OPERATIONS} SET total=99;',
        'freeze': f"UPDATE {TARGETS} SET status='applied';",
        'limit': "UPDATE boss SET boss_stone=99 WHERE user_id=NEW.user_id;",
        'target': f"UPDATE {TARGETS} SET previous_stone=99 WHERE user_id=NEW.user_id;",
        'progress': f'UPDATE {OPERATIONS} SET completed=99;',
    }[step]
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute(f'CREATE TRIGGER refuse_reset {timing} {event} ON {table} BEGIN '
                    f'UPDATE reset_probe SET value=0; {mutation} END')


@pytest.mark.parametrize('mutation', ["SELECT 1",
                                     f"UPDATE {TARGETS} SET status='invalid' WHERE user_id='u2'",
                                     f'UPDATE {OPERATIONS} SET completed=99'])
def test_corrupt_running_progress_fails_without_guessing_or_overwriting(state, mutation):
    state.repo.reset(DAY, chunk_size=1)
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute(mutation)
    before = rows(state)
    result = state.repo.reset(DAY)
    assert result.reason == 'world_boss_reset_progress_invalid'
    assert result.subject == DAY and rows(state) == before


@pytest.mark.parametrize('value,reason', [('bad', 'boss_stone_invalid_numeric_value'),
                                        (1.5, 'boss_stone_invalid_numeric_value'),
                                        (float(2**54), 'boss_stone_precision_lost_real')])
def test_invalid_limit_preserves_reason_and_current_chunk(state, value, reason):
    state.repo.reset(DAY, chunk_size=1)
    with DatabaseUnitOfWork(state.database) as uow:
        if isinstance(value, float):
            uow.execute('ALTER TABLE boss RENAME TO old_boss')
            uow.execute("SELECT 1")
            uow.execute('INSERT INTO boss SELECT * FROM old_boss')
        uow.execute("UPDATE boss SET boss_stone=? WHERE user_id='u2'", (value,))
    before = rows(state)
    result = state.repo.reset(DAY)
    assert (result.reason, result.subject) == (reason, 'u2') and rows(state) == before


@pytest.mark.parametrize('step', ['operation', 'freeze', 'limit', 'target', 'progress'])
def test_legacy_facade_uses_same_rejection_and_recovery_contract(state, step):
    from nonebot_plugin_xiuxian_2.features.boss.transaction_service import WorldBossDailyLimitResetService
    service = WorldBossDailyLimitResetService(state.database, clock=state.clock)
    if step not in {'operation', 'freeze'}:
        assert service.reset(DAY, chunk_size=1).completed == 1
    fault(state, step, 'ignore')
    before = rows(state)
    result = service.reset(DAY)
    assert result.reason == f'world_boss_reset_{step}_write_rejected' and rows(state) == before
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute("SELECT 1")
    assert service.reset(DAY).task_status == 'completed'
    assert service.reset(DAY).status == 'duplicate'


@pytest.mark.parametrize('reason', ['schema_missing', 'world_boss_reset_operation_write_rejected',
                                  'world_boss_reset_freeze_write_rejected', 'world_boss_reset_limit_write_rejected',
                                  'world_boss_reset_target_write_rejected', 'world_boss_reset_progress_write_rejected',
                                  'world_boss_reset_progress_invalid', 'boss_stone_invalid_numeric_value',
                                  'previous_stone_precision_lost_real'])
@pytest.mark.parametrize('onebot,markdown,send_fails', [(True, True, False), (False, False, False),
                                                     (False, True, False), (False, True, True)])
def test_known_failure_survives_admin_reply_and_adapter_fallback(state, reason, onebot, markdown, send_fails):
    from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import WorldBossDailyLimitResetResult
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils
    result = WorldBossDailyLimitResetResult('state_changed', DAY, task_status='running', total=2, completed=1,
                                          reason=reason, subject='subject-test')
    args = SimpleNamespace(extract_plain_text=lambda: '')
    event = SimpleNamespace(get_user_id=lambda: 'admin')
    captured = AsyncMock()
    with patch.object(boss, 'set_boss_limits_reset', new=AsyncMock(return_value=result)), \
            patch.object(admin, 'handle_send', captured):
        with pytest.raises(FinishedException):
            asyncio.run(admin.boss_reset_(object(), event, args))
    reply = captured.call_args.args[2]
    assert reason in reply and '主体：subject-test' in reply and '重置完成' not in reply
    bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: 'OneBot V11' if onebot else 'QQ'))
    config = SimpleNamespace(markdown_status=markdown, markdown_id='', markdown_id2='', markdown_button_status=False,
                             at_sender=False, message_optimization=False, img=False)
    plain, md = AsyncMock(), AsyncMock(side_effect=RuntimeError('isolated delivery failure') if send_fails else None)
    with patch.object(utils, 'XiuConfig', return_value=config), patch.object(utils, 'get_chat_scene', return_value='group'), \
            patch.object(utils, 'is_group_event', return_value=True), \
            patch.object(utils, 'get_real_id_async', new=AsyncMock(return_value='')), \
            patch.object(utils, '_send_event_message', plain), patch.object(utils, '_send_markdown_or_keyboard', md):
        asyncio.run(utils.handle_send(bot, event, reply))
    if onebot or not markdown or send_fails:
        plain.assert_awaited_once()
        assert plain.call_args.kwargs['message'] == reply
    else:
        assert reason in md.call_args.args[2] and 'subject-test' in md.call_args.args[2]


