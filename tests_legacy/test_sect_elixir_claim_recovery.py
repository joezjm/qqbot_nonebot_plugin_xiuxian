"""Verify daily elixir handoff, durable failure reasons and same-request recovery."""
import asyncio
import json
from tests import mysql_client
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from nonebot.exception import FinishedException, ProcessException

from tests.test_sect_elixir_claim_transaction import make_database
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.sect.application import SectApplication
from nonebot_plugin_xiuxian_2.features.sect.repository import SectRenameSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, OperationLedger
from nonebot_plugin_xiuxian_2.compatibility.legacy_sect_elixir_claim import SectElixirClaimService

REWARDS = [(1999, 'first', 'pill', 1), (2001, 'second', 'pill', 2)]
REQUEST = dict(operation_id='claim', user_id='u1', sect_id=7, contribution_required=100,
               materials_required=100, rewards=REWARDS, max_goods_num=999)


@pytest.fixture
def database(tmp_path):
    path = tmp_path / 'claim.db'
    make_database(path)
    with DatabaseUnitOfWork(path) as uow:
        OperationLedger().ensure_schema(uow)
        uow.execute("SELECT 1")
        uow.execute('CREATE TABLE isolated_effect(value TEXT)')
        uow.execute("INSERT INTO back VALUES('u1',1999,'old','pill',4,'original','original',2)")
    return path


def snapshot(database):
    with DatabaseUnitOfWork(database, read_only=True) as uow:
        return tuple(uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in
                     ('user_xiuxian', 'sects', 'back', 'sect_elixir_claim_operations', 'isolated_effect'))


def install_fault(database, step, action):
    table, verb, condition, rewrite = {
        'item': ('back', 'INSERT', 'WHEN NEW.goods_id=2001', "UPDATE back SET goods_num=99 WHERE goods_id=2001;"),
        'existing_item': ('back', 'UPDATE', 'WHEN NEW.goods_id=1999', "UPDATE back SET bind_num=99 WHERE goods_id=1999;"),
        'user': ('user_xiuxian', 'UPDATE', '', 'UPDATE user_xiuxian SET sect_elixir_get=0;'),
        'receipt': ('sect_elixir_claim_operations', 'INSERT', '', "UPDATE sect_elixir_claim_operations SET rewards='[]';"),
        'eligibility': ('sect_elixir_claim_operations', 'INSERT', '', 'UPDATE sects SET sect_materials=0;'),
    }[step]
    if action == 'late':
        table, verb, condition = 'sect_elixir_claim_operations', 'INSERT', ''
    body = 'SELECT RAISE(IGNORE);' if action == 'ignore' else "SELECT RAISE(ABORT,'isolated claim abort');" if action == 'abort' else rewrite
    timing = 'BEFORE' if action in {'ignore', 'abort'} else 'AFTER'
    with DatabaseUnitOfWork(database) as uow:
        uow.execute(f'CREATE TRIGGER refuse_claim {timing} {verb} ON {table} {condition} '
                    "BEGIN INSERT INTO isolated_effect VALUES('effect'); " + body + ' END')


@pytest.mark.parametrize('sql,reason', [
    ("UPDATE back SET goods_num='broken' WHERE goods_id=1999", 'sect_elixir_inventory_invalid_numeric_value'),
    ("UPDATE back SET bind_num='broken' WHERE goods_id=1999", 'sect_elixir_bound_invalid_numeric_value'),
    ("UPDATE back SET bind_num=5 WHERE goods_id=1999", 'sect_elixir_inventory_invalid'),
    ("UPDATE user_xiuxian SET sect_contribution='broken'", 'sect_contribution_invalid_numeric_value'),
    ("UPDATE user_xiuxian SET sect_elixir_get='broken'", 'sect_elixir_get_invalid_numeric_value'),
    ("UPDATE sects SET elixir_room_level='broken'", 'elixir_room_level_invalid_numeric_value'),
    ("UPDATE sects SET sect_materials='broken'", 'sect_materials_invalid_numeric_value'),
])
def test_bad_data_has_specific_reason_and_zero_business_writes(database, sql, reason):
    with DatabaseUnitOfWork(database) as uow:
        uow.execute(sql)
    before = snapshot(database)
    result = SectRenameSqlRepository(database).claim_elixir(**REQUEST)
    assert result['reason'] == reason and snapshot(database) == before


@pytest.mark.parametrize('error', [DomainError('sect_elixir_user_write_rejected', 'private sql', {'subject': 'u1'}),
                                 RuntimeError('private sql'), DomainError('unmapped_test_code', 'private sql')])
def test_real_handler_known_unknown_reply_and_failed_delivery_propagation(error):
    from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as module
    event = SimpleNamespace(get_user_id=lambda: 'u1')
    send = AsyncMock()
    with patch.object(module, '_claim_sect_elixir', AsyncMock(side_effect=error)), \
            patch.object(module, 'handle_send', send), patch.object(module.sect_elixir_get, 'finish', AsyncMock(side_effect=FinishedException)):
        with pytest.raises(FinishedException):
            asyncio.run(module.sect_elixir_get_(None, event))
    text = send.call_args.args[2]
    assert 'private sql' not in text
    assert ('已领标志' in text) if getattr(error, 'code', '') == 'sect_elixir_user_write_rejected' else ('定位号' in text)
    delivery = RuntimeError('isolated failed delivery')
    with patch.object(module, '_claim_sect_elixir', AsyncMock(side_effect=error)), \
            patch.object(module, 'handle_send', AsyncMock(side_effect=delivery)):
        with pytest.raises(RuntimeError) as caught:
            asyncio.run(module.sect_elixir_get_(None, event))
    assert caught.value is delivery


@pytest.mark.parametrize('flow', [FinishedException(), ProcessException()])
def test_normal_matcher_flow_is_not_converted_to_failure(flow):
    from nonebot_plugin_xiuxian_2.features.sect.presentation import sect_commands as module
    with patch.object(module, '_claim_sect_elixir', AsyncMock(side_effect=flow)), patch.object(module, 'handle_send', AsyncMock()) as send:
        with pytest.raises(type(flow)) as caught:
            asyncio.run(module.sect_elixir_get_(None, None))
    assert caught.value is flow and not send.called


