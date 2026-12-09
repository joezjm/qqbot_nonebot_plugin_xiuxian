"""Real player commands observe daily maintenance and recover after task failure."""
from tests import mysql_client
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED

from tests.parameter_cases_auction import fire
from tests.parameter_cases_guishi_return import integrity
from tests.parameter_cases_market import FixedClock
from tests.parameter_cases_sect_body import sect_module, seed_sect, sect_rows


@contextmanager
def setup(probe):
    from nonebot_plugin_xiuxian_2.features.scheduler.presentation import scheduler_commands as scheduled
    module, database = sect_module(), probe.context.paths.game_db
    first = seed_sect(probe, members=False)
    sects = [first]
    for uid, key, name in (('900002', 'daily-second', '参数降级宗'), ('900003', 'daily-third', '参数失效宗')):
        probe.player(uid, stone=10**12, sect_id=None, sect_position=None)
        created = module.sect_application.create_sect(key, uid, name, 0, 0)
        assert created.applied, created
        sects.append(created.sect_id)
    for sid, level, materials in zip(sects, (1, 2, 1), (1000, 500, 100)):
        probe.seed(database, 'UPDATE sects SET elixir_room_level=?,sect_materials=? WHERE sect_id=?', (level, materials, sid))
    for uid in ('900001', '900002', '900003'):
        probe.player(uid, sect_task=module.config['每日宗门任务次上限'], sect_elixir_get=1, sect_contribution=10**12)
    clock = FixedClock(datetime(2026, 11, 17, 16, 1, tzinfo=timezone.utc))
    config = deepcopy(module.config)
    for key, value in (('1', 200), ('2', 600)):
        config['宗门丹房参数']['elixir_room_level'][key]['level_up_cost']['建设度'] = value
    with patch.object(module, 'runtime_clock', clock), patch.object(module, 'config', config):
        yield SimpleNamespace(module=module, scheduled=scheduled, database=database, clock=clock, sects=sects)


def snapshot(probe):
    game, trade, player = probe.context.paths.game_db, probe.context.paths.trade_db, probe.context.paths.player_db
    return (probe.rows(game, 'SELECT * FROM user_xiuxian ORDER BY user_id'), sect_rows(probe),
            probe.rows(game, 'SELECT * FROM user_cd ORDER BY user_id'),
            probe.rows(game, 'SELECT * FROM sect_daily_reset_operations ORDER BY business_date'),
            probe.rows(game, 'SELECT * FROM sect_elixir_claim_operations ORDER BY operation_id'),
            probe.rows(game, 'SELECT * FROM back ORDER BY user_id,goods_id'),
            probe.rows(game, 'SELECT * FROM domain_outbox ORDER BY event_id'),
            probe.rows(game, 'SELECT * FROM operation_ledger ORDER BY operation_id'),
            probe.rows(trade, 'SELECT * FROM guishi_info ORDER BY user_id'),
            probe.rows(trade, 'SELECT * FROM guishi_item ORDER BY id'),
            probe.rows(trade, 'SELECT * FROM auction_player_upload ORDER BY user_id,item_id'),
            probe.rows(player, 'SELECT * FROM boss ORDER BY user_id'),
            probe.rows(player, 'SELECT * FROM statistics ORDER BY user_id'),
            probe.rows(game, 'SELECT * FROM sect_task_state ORDER BY user_id,period'),
            probe.rows(game, 'SELECT * FROM sect_task_claim_operations ORDER BY operation_id'))


async def read_sect(probe, state, actor, materials, level):
    before = snapshot(probe)
    reply = await probe.command('宗门信息', actor=actor)
    text = reply.replace('\r\n', '\n').replace('\r', '\n')
    name = state.module.config['宗门丹房参数']['elixir_room_level'][str(level)]['name'] if level else '暂无'
    assert f'宗门拥有资材\n> {materials}' in text and f'宗门丹房\n> {name}' in text, text
    assert snapshot(probe) == before
    return reply


async def message_contract(reply, token):
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils
    event = SimpleNamespace(get_user_id=lambda: '900001')
    for onebot, markdown, send_fails in ((True, True, False), (False, False, False),
                                        (False, True, False), (False, True, True)):
        bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: 'OneBot V11' if onebot else 'QQ'))
        config = SimpleNamespace(markdown_status=markdown, markdown_id='', markdown_id2='', markdown_button_status=False,
                                 at_sender=False, message_optimization=False, img=False)
        plain, md = AsyncMock(), AsyncMock(side_effect=RuntimeError('isolated daily delivery failure') if send_fails else None)
        with patch.object(utils, 'XiuConfig', return_value=config), patch.object(utils, 'get_chat_scene', return_value='group'), \
                patch.object(utils, 'is_group_event', return_value=True), \
                patch.object(utils, 'get_real_id_async', new=AsyncMock(return_value='')), \
                patch.object(utils, '_send_event_message', plain), patch.object(utils, '_send_markdown_or_keyboard', md):
            await utils.handle_send(bot, event, reply, md_type='宗门', k1='宗门', v1='我的宗门')
        if onebot or not markdown or send_fails:
            plain.assert_awaited_once()
            assert plain.call_args.kwargs['message'] == reply
        else:
            md.assert_awaited_once()
            assert token in md.call_args.args[2]


async def task_command(probe, command, *, number):
    from nonebot_plugin_xiuxian_2.adapters.nonebot.cooldown import _shutdown_cooldown_runtimes
    # Expire only the isolated probe timers; command guards and stamina still run.
    _shutdown_cooldown_runtimes()
    return await probe.command(command, number=number)

