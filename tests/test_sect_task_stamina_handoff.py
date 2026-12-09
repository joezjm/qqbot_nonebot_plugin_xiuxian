"""Task stamina charges and their permanent receipts must commit together."""
from tests import mysql_client
import asyncio
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
import nonebot
from nonebot.exception import FinishedException

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.base.migrations import apply_base_stamina_operations
from nonebot_plugin_xiuxian_2.features.base.stamina_application import PlayerStaminaApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


@pytest.fixture
def stamina(tmp_path):
    database = tmp_path / 'stamina.db'
    with DatabaseUnitOfWork(database) as uow:
        uow.execute('DROP TRIGGER refuse_stamina')
        uow.execute("INSERT INTO user_xiuxian VALUES('user',10)")
        uow.execute('CREATE TABLE isolated_effect(value TEXT)')
        apply_base_stamina_operations(uow)
    return SimpleNamespace(database=database, app=PlayerStaminaApplication(database))


def snapshot(stamina):
    with DatabaseUnitOfWork(stamina.database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in
                     ('user_xiuxian', 'player_stamina_operations', 'isolated_effect'))


@pytest.mark.parametrize('reason', ['stamina_user_write_rejected', 'stamina_receipt_write_rejected',
                                  'stamina_receipt_invalid', 'schema_missing', 'operation_conflict'])
@pytest.mark.parametrize('delivery_fails', [True, False])
def test_shared_cooldown_preserves_specific_charge_refusal_and_failed_delivery(reason, delivery_fails):
    nonebot.init()
    from nonebot_plugin_xiuxian_2.adapters.nonebot import cooldown as lay_out
    class PrivateEvent:
        user_id = 'user'
        def get_user_id(self):
            return self.user_id
    matcher = SimpleNamespace(plugin_name='', module_name='', commands=set(),
                              finish=AsyncMock(side_effect=FinishedException))
    dependency = lay_out.Cooldown(cd_time=0, stamina_cost=3).dependency
    sent = AsyncMock(side_effect=RuntimeError('isolated failed delivery') if delivery_fails else None)
    config = SimpleNamespace(at_response=False, admin_debug=False)
    result = {'status': 'state_changed', 'reason': reason, 'subject': 'request', 'stamina': 10}
    if reason in {'schema_missing', 'operation_conflict'}:
        result = {'status': reason, 'stamina': None}
    refusal = DomainError(reason, 'private sql', {'subject': 'request'}) if reason == 'stamina_receipt_invalid' else None
    with patch.object(lay_out, 'PrivateMessageEvent', PrivateEvent), \
            patch.object(lay_out, 'patch_context', side_effect=lambda bot, event: (bot, event)), \
            patch.object(lay_out, 'XiuConfig', return_value=config), \
            patch.object(lay_out, 'JsonConfig', return_value=SimpleNamespace(read_data=lambda: {'private': True})), \
            patch.object(lay_out, 'limit_all_run', return_value=None), patch.object(lay_out, 'ADMIN_IDS', set()), \
            patch.object(lay_out, 'check_user', return_value=(True, {'user_id': 'user', 'user_stamina': 10}, '')), \
            patch.object(lay_out, 'consume_player_stamina', return_value=result, side_effect=refusal), patch.object(lay_out, 'handle_send', sent):
        with pytest.raises(RuntimeError if delivery_fails else FinishedException):
            asyncio.run(dependency(bot=SimpleNamespace(), matcher=matcher, event=PrivateEvent()))
    text = sent.call_args.args[2]
    from nonebot_plugin_xiuxian_2.core.player_reasons import reason_text
    assert reason_text(reason) in text
    assert 'private sql' not in text and '状态已更新' not in text
    if reason.endswith('write_rejected'):
        assert '已撤销' in text
