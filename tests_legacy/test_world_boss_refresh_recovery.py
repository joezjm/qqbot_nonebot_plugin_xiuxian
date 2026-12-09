"""Full refresh must commit both state and receipt before publishing its cache."""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import nonebot
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler

nonebot.init()

from nonebot_plugin_xiuxian_2.bootstrap import legacy
from nonebot_plugin_xiuxian_2.compatibility.scheduler import DeferredScheduler
from nonebot_plugin_xiuxian_2.features.boss.application import BossApplication
from nonebot_plugin_xiuxian_2.features.boss.migrations import apply_boss_player_schema
from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import WorldBossFullRefreshSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as boss


CONFIG = {"Boss名字": ["refresh-boss"], "Boss灵石": {"练气境": [100]}, "Boss倍率": {}}
BOSS = {"name": "refresh-boss", "jj": "练气境", "气血": 1000, "总血量": 1000,
        "真元": 100, "攻击": 10, "max_stone": 100, "stone": 100}


@pytest.fixture
def state(tmp_path):
    database = tmp_path / 'player.db'
    with DatabaseUnitOfWork(database) as uow:
        apply_boss_player_schema(uow)
        uow.execute("INSERT INTO world_boss_state VALUES('global','[]','old',0)")
        uow.execute("INSERT INTO boss VALUES('side-effect',7,9,2)")
    repo = WorldBossFullRefreshSqlRepository(database, lambda: CONFIG)
    app = BossApplication(tmp_path / 'game.db', database, full_refresh_config_loader=lambda: CONFIG)
    moment = datetime(2026, 11, 17, 10, tzinfo=timezone.utc)
    clock = SimpleNamespace(moment=moment)
    clock.now = lambda: clock.moment
    config = dict(CONFIG, Boss生成时间参数={'hours': 1, 'minutes': 0})
    with patch.object(boss, 'boss_application', app), \
            patch.object(boss, '_world_boss_full_refresh_service_instance', None), \
            patch.object(boss, 'runtime_clock', clock), patch.object(boss, 'config', config), \
            patch.object(boss, 'get_boss_config', return_value=CONFIG), \
            patch.object(boss, 'create_all_bosses', return_value=[deepcopy(BOSS)]), \
            patch.object(boss, 'group_boss', {'global': []}), \
            patch.object(boss.old_boss_info, 'data', {'global': []}), patch.object(boss, 'groups', []):
        yield SimpleNamespace(database=database, repo=repo, app=app, clock=clock, config=config)


def refresh(repo, **changes):
    values = dict(operation_id='refresh-test', trigger='scheduled', expected_revision=0,
                  expected_bosses=[], expected_config=repo.config_snapshot(CONFIG, ['练气境']), bosses=[BOSS])
    values.update(changes)
    return repo.refresh(**values)


def rows(state):
    with DatabaseUnitOfWork(state.database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table}') for table in
                     ('world_boss_state', 'world_boss_full_refresh_operations', 'boss'))


async def fire(callback):
    scheduler = AsyncIOScheduler(timezone='Asia/Shanghai')
    event = asyncio.get_running_loop().create_future()
    scheduler.add_listener(lambda result: event.set_result(result), EVENT_JOB_ERROR | EVENT_JOB_EXECUTED)
    scheduler.add_job(callback, 'date')
    scheduler.start()
    try:
        return await asyncio.wait_for(event, timeout=3)
    finally:
        scheduler.shutdown(wait=False)
        await asyncio.sleep(0)


@pytest.mark.parametrize('value', ['broken-json', '[]', '{"bosses":[1],"revision":1,"trigger":"scheduled"}'])
def test_corrupt_receipt_is_not_replayed_as_success_or_overwritten(state, value):
    assert asyncio.run(fire(boss.generate_all_bosses_task)).code == EVENT_JOB_EXECUTED
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute('UPDATE world_boss_full_refresh_operations SET result_json=?', (value,))
    before = rows(state)
    outcome = asyncio.run(fire(boss.generate_all_bosses_task))
    assert outcome.code == EVENT_JOB_ERROR and 'world_boss_refresh_receipt_invalid' in str(outcome.exception)
    assert rows(state) == before


@pytest.mark.parametrize('changes,reason,subject', [
    ({'expected_revision': 99}, 'session_changed', 'global'),
    ({'expected_config': {}}, 'config_changed', 'boss_config'),
    ({'bosses': [{**BOSS, 'name': 'invalid'}]}, 'world_boss_generated_invalid', 'generated_bosses'),
])
def test_known_rejections_keep_reason_and_subject_without_writes(state, changes, reason, subject):
    before = rows(state)
    result = refresh(state.repo, **changes)
    assert not result.succeeded and (result.reason, result.subject) == (reason, subject)
    assert rows(state) == before


@pytest.mark.parametrize('settings', [{'hours': -1, 'minutes': 0}, {'hours': 1.5, 'minutes': 0},
                                      {'hours': True, 'minutes': 0}, {'minutes': 1}, {'hours': 1, 'minutes': 'bad'}])
def test_invalid_schedule_fails_startup_and_callback_with_same_reason(state, settings):
    state.config['Boss生成时间参数'] = settings
    with patch.object(boss, 'scheduler') as scheduler:
        with pytest.raises(Exception, match='world_boss_schedule_invalid'):
            asyncio.run(boss.set_boss_generation())
        scheduler.add_job.assert_not_called()
    outcome = asyncio.run(fire(boss.generate_all_bosses_task))
    assert outcome.code == EVENT_JOB_ERROR and 'world_boss_schedule_invalid' in str(outcome.exception)


@pytest.mark.parametrize('onebot', [True, False])
@pytest.mark.parametrize('reason', ['schema_missing', 'operation_conflict', 'config_changed', 'session_changed',
                                  'world_boss_generated_invalid', 'world_boss_state_invalid',
                                  'world_boss_refresh_receipt_invalid', 'world_boss_refresh_state_write_rejected',
                                  'world_boss_refresh_receipt_write_rejected'])
def test_manual_failure_reason_and_subject_survive_real_plain_delivery(state, onebot, reason):
    from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import WorldBossFullRefreshResult
    from nonebot_plugin_xiuxian_2.infrastructure.messaging.delivery import MessageDeliveryService
    bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: 'OneBot V11' if onebot else 'QQ'))
    event = SimpleNamespace(message_id='manual-test', get_user_id=lambda: 'admin')
    args = SimpleNamespace(extract_plain_text=lambda: '')
    result = WorldBossFullRefreshResult('state_changed', reason=reason, subject='subject-test')
    sent = AsyncMock(return_value={'id': 'sent-test'})
    path = 'nonebot_plugin_xiuxian_2.infrastructure.messaging.delivery.'
    with patch.object(boss, '_refresh_all_world_bosses', return_value=result), \
            patch.object(boss, 'delivery_service', MessageDeliveryService()), \
            patch(path+'get_chat_scene', return_value='group'), patch(path+'get_group_id', return_value='group-test'), \
            patch(path+'get_message_reference_id', return_value=None), patch(path+'send_group_message', sent):
        asyncio.run(boss.generate_all_bosses(bot, event, args))
    reply = sent.call_args.kwargs['message']
    assert reason in reply and '主体：subject-test' in reply
    assert sent.call_args.kwargs['source_message_id'] == 'manual-test'
