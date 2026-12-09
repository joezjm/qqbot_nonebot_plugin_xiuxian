"""Manual spawn must hand off the same durable session as scheduled refresh."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
import json

import pytest
from nonebot.exception import FinishedException, StopPropagation
from apscheduler.events import EVENT_JOB_EXECUTED

from tests.test_world_boss_refresh_recovery import BOSS, CONFIG, state, fire
from nonebot_plugin_xiuxian_2.features.boss.world_boss_repository import (
    WorldBossManualSpawnResult, WorldBossManualSpawnSqlRepository,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.boss.presentation import boss_commands as boss


def spawn(repo, **changes):
    values = dict(operation_id='spawn-test', expected_revision=0, expected_bosses=[],
                  expected_config=repo.config_snapshot(CONFIG, '练气境'), boss=BOSS)
    values.update(changes)
    return repo.spawn(**values)


def snapshot(state):
    with DatabaseUnitOfWork(state.database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table}') for table in
                     ('world_boss_state', 'world_boss_manual_spawn_operations', 'boss'))


@pytest.mark.parametrize('changes,reason,subject', [
    ({'expected_revision': 1}, 'session_changed', 'global'),
    ({'expected_config': {}}, 'config_changed', 'boss_config'),
    ({'boss': {**BOSS, 'stone': -1}}, 'world_boss_generated_invalid', '练气境'),
])
def test_known_rejection_is_precise_and_zero_write(state, changes, reason, subject):
    repo = WorldBossManualSpawnSqlRepository(state.database, lambda: CONFIG)
    before = snapshot(state)
    result = spawn(repo, **changes)
    assert not result.succeeded and (result.reason, result.subject) == (reason, subject)
    assert snapshot(state) == before


@pytest.mark.parametrize('value', ['broken-json', '{}', '[1]'])
def test_bad_session_does_not_get_silently_filtered_or_overwritten(state, value):
    repo = WorldBossManualSpawnSqlRepository(state.database, lambda: CONFIG)
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute('UPDATE world_boss_state SET bosses=?', (value,))
    before = snapshot(state)
    result = spawn(repo)
    assert result.reason == 'world_boss_state_invalid' and snapshot(state) == before


@pytest.mark.parametrize('column,value', [('result_json', 'bad'), ('result_json', '[]'),
                                         ('result_json', '{"bosses":[{}],"boss":{},"revision":1}'),
                                         ('payload', 'bad'), ('payload', '{}')])
def test_bad_receipt_is_explicit_and_never_overwritten(state, column, value):
    repo = WorldBossManualSpawnSqlRepository(state.database, lambda: CONFIG)
    assert spawn(repo).status == 'spawned'
    with DatabaseUnitOfWork(state.database) as uow:
        uow.execute(f'UPDATE world_boss_manual_spawn_operations SET {column}=?', (value,))
    before = snapshot(state)
    with pytest.raises(Exception, match='world_boss_spawn_receipt_invalid'):
        repo.get_result('spawn-test')
    assert snapshot(state) == before


@pytest.mark.parametrize('appointed', [False, True])
def test_unknown_fault_and_normal_flow_and_failed_delivery_propagate(state, appointed):
    handler = boss.create_appointed_ if appointed else boss.create_
    args = SimpleNamespace(extract_plain_text=lambda: '练气境' if appointed else '')
    event = SimpleNamespace(message_id='manual-test', get_user_id=lambda: 'admin')
    error, delivery = RuntimeError('isolated spawn fault'), RuntimeError('isolated spawn reply fault')
    generate, sent = Mock(side_effect=error), AsyncMock()
    with patch.object(boss, '_spawn_world_boss', generate), patch.object(boss, 'handle_send', sent), \
            patch.object(boss, 'assign_bot', new=AsyncMock(return_value=(object(), None))), \
            patch.object(boss, 'report_exception', return_value='定位号：manual-test') as report:
        with pytest.raises(FinishedException):
            asyncio.run(handler(object(), event, args))
        assert report.call_args.args[1] is error and '定位号：manual-test' in sent.call_args.args[2]
        sent.side_effect = delivery
        with pytest.raises(RuntimeError) as caught:
            asyncio.run(handler(object(), event, args))
        assert caught.value is delivery
        for flow in (FinishedException(), StopPropagation()):
            generate.side_effect = flow
            report.reset_mock()
            sent.reset_mock()
            with pytest.raises(type(flow)) as caught:
                asyncio.run(handler(object(), event, args))
            assert caught.value is flow
            report.assert_not_called()
            sent.assert_not_called()


@pytest.mark.parametrize('reason', ['schema_missing', 'operation_conflict', 'config_changed', 'session_changed',
                                  'world_boss_generated_invalid', 'world_boss_realm_invalid', 'world_boss_name_invalid',
                                  'world_boss_state_invalid', 'world_boss_spawn_receipt_invalid',
                                  'world_boss_spawn_state_write_rejected', 'world_boss_spawn_receipt_write_rejected'])
@pytest.mark.parametrize('onebot,markdown,send_fails', [(True, True, False), (False, False, False),
                                                     (False, True, False), (False, True, True)])
def test_specific_rejection_survives_adapter_reply_and_markdown_fallback(state, reason, onebot, markdown, send_fails):
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils
    result = WorldBossManualSpawnResult('state_changed', reason=reason, subject='subject-test')
    event = SimpleNamespace(message_id='manual-test', get_user_id=lambda: 'admin')
    args = SimpleNamespace(extract_plain_text=lambda: '练气境')
    captured = AsyncMock()
    with patch.object(boss, '_spawn_world_boss', return_value=result), patch.object(boss, 'handle_send', captured), \
            patch.object(boss, 'assign_bot', new=AsyncMock(return_value=(object(), None))):
        with pytest.raises(FinishedException):
            asyncio.run(boss.create_appointed_(object(), event, args))
    reply = captured.call_args.args[2]
    assert reason in reply and '主体：subject-test' in reply and '已生成' not in reply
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
