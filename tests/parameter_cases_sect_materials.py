"""Scheduled sect grants, recovery and player reads in migrated isolated databases."""
from contextlib import contextmanager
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
    module = sect_module()
    sid = seed_sect(probe)
    database = probe.context.paths.game_db
    probe.player(power=300)
    probe.player('900002', power=100)
    probe.seed(database, 'UPDATE sects SET sect_scale=120,sect_materials=50,combat_power=0 WHERE sect_id=?', (sid,))
    clock = FixedClock(datetime(2026, 11, 17, 15, 59, 59, 999999, tzinfo=timezone.utc))
    config = dict(module.config, **{'发放宗门资材': dict(module.config['发放宗门资材'], **{'倍率': 2})})
    with patch.object(module, 'runtime_clock', clock), patch.object(module, 'config', config):
        yield SimpleNamespace(module=module, clock=clock, sid=sid, database=database)


def receipts(probe):
    return probe.rows(probe.context.paths.game_db,
        'SELECT grant_key,sect_id,materials,combat_power FROM sect_scheduled_material_grants ORDER BY grant_key,sect_id')


def unrelated_assets(probe):
    game, trade, player = probe.context.paths.game_db, probe.context.paths.trade_db, probe.context.paths.player_db
    return (probe.rows(game, 'SELECT * FROM user_xiuxian ORDER BY user_id'),
            probe.rows(game, 'SELECT * FROM user_cd ORDER BY user_id'),
            probe.rows(game, 'SELECT * FROM back ORDER BY user_id,goods_id'),
            probe.rows(game, 'SELECT * FROM domain_outbox ORDER BY event_id'),
            probe.rows(game, 'SELECT * FROM operation_ledger ORDER BY operation_id'),
            probe.rows(trade, 'SELECT * FROM guishi_info ORDER BY user_id'),
            probe.rows(trade, 'SELECT * FROM guishi_item ORDER BY id'),
            probe.rows(trade, 'SELECT * FROM auction_player_upload ORDER BY user_id,item_id'),
            probe.rows(player, 'SELECT * FROM boss ORDER BY user_id'),
            probe.rows(player, 'SELECT * FROM statistics ORDER BY user_id'))


async def read_materials(probe, state, materials, power=400, *, alias=False):
    before = (sect_rows(probe), receipts(probe), unrelated_assets(probe))
    reply = await probe.command('宗门信息' if alias else '我的宗门')
    rendered = reply.replace('\r\n', '\n').replace('\r', '\n')
    assert f'宗门拥有资材\n> {materials}' in rendered and f'宗门战力\n> {power}' in rendered, reply
    assert '参数测试宗' in reply
    assert (sect_rows(probe), receipts(probe), unrelated_assets(probe)) == before
    return reply


async def transport_contract(reply):
    from nonebot_plugin_xiuxian_2.adapters.nonebot import message_helpers as utils
    event = SimpleNamespace(get_user_id=lambda: '900001')
    for onebot, markdown, send_fails in ((True, True, False), (False, False, False),
                                        (False, True, False), (False, True, True)):
        bot = SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: 'OneBot V11' if onebot else 'QQ'))
        config = SimpleNamespace(markdown_status=markdown, markdown_id='', markdown_id2='', markdown_button_status=False,
                                 at_sender=False, message_optimization=False, img=False)
        plain = AsyncMock()
        md = AsyncMock(side_effect=RuntimeError('isolated material delivery failure') if send_fails else None)
        with patch.object(utils, 'XiuConfig', return_value=config), patch.object(utils, 'get_chat_scene', return_value='group'), \
                patch.object(utils, 'is_group_event', return_value=True), \
                patch.object(utils, 'get_real_id_async', new=AsyncMock(return_value='')), \
                patch.object(utils, '_send_event_message', plain), patch.object(utils, '_send_markdown_or_keyboard', md):
            await utils.handle_send(bot, event, reply, md_type='宗门', k1='加入', v1='宗门加入')
        if onebot or not markdown or send_fails:
            plain.assert_awaited_once()
            assert plain.call_args.kwargs['message'] == reply
        else:
            md.assert_awaited_once()
            assert '宗门拥有资材' in md.call_args.args[2] and '宗门战力' in md.call_args.args[2]
            assert '> 530' in md.call_args.args[2] and '> 400' in md.call_args.args[2]
        if onebot:
            md.assert_not_awaited()


