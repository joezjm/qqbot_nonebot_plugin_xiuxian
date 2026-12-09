"""Settlement must survive rejected writes without closing an unpaid session."""
import asyncio
import json
from tests import mysql_client
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED

from tests.test_auction_settlement_delivery import AuctionDeliveryFixture
from tests.test_auction_schedule import trade, fire
from nonebot_plugin_xiuxian_2.features.auction.query_application import AuctionQueryApplication
from nonebot_plugin_xiuxian_2.features.auction.session_start_application import AuctionSessionStartApplication
from nonebot_plugin_xiuxian_2.features.auction.settlement import AuctionSettlementApplication
from nonebot_plugin_xiuxian_2.features.auction.settlement_repository import AuctionSettlementSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema


TARGETS = (
    ('back', 'auction_settlement_inventory_write_rejected'),
    ('seller', 'auction_settlement_balance_write_rejected'),
    ('loser', 'auction_settlement_balance_write_rejected'),
    ('auction_pending_items', 'auction_settlement_pending_write_rejected'),
    ('auction_history', 'auction_settlement_history_write_rejected'),
    ('auction_current', 'auction_settlement_item_delete_rejected'),
    ('auction_sessions', 'auction_settlement_session_write_rejected'),
    ('auction_session_operations', 'auction_settlement_receipt_write_rejected'),
)


@pytest.fixture
def settlement(tmp_path):
    fixture = AuctionDeliveryFixture(tmp_path)
    fixture.add_auction(bids={'winner': 900, 'loser': 700})
    with DatabaseUnitOfWork(fixture.database) as uow:
        apply_platform_schema(uow)
    return fixture


def snapshot(fixture):
    with DatabaseUnitOfWork(fixture.database, read_only=True) as uow:
        return [uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in (
            'user_xiuxian', 'back', 'auction_pending_items', 'auction_history', 'auction_current',
            'auction_sessions', 'auction_session_operations', 'domain_outbox')]


def install_fault(fixture, target, mode):
    if target == 'auction_pending_items':
        fixture.give('winner', 1001, 99)
    table = 'user_xiuxian' if target in {'seller', 'loser'} else target
    event = 'UPDATE' if target in {'seller', 'loser', 'auction_sessions'} else 'DELETE' if target == 'auction_current' else 'INSERT'
    condition = f"WHEN NEW.user_id='{target}'" if table == 'user_xiuxian' else ''
    if mode == 'ignore':
        body = "UPDATE user_xiuxian SET stone=1 WHERE user_id='winner'; SELECT RAISE(IGNORE);"
        timing = 'BEFORE'
    else:
        timing = 'AFTER'
        body = {
            'back': 'UPDATE back SET goods_num=goods_num+1 WHERE user_id=NEW.user_id AND goods_id=NEW.goods_id;',
            'seller': "UPDATE user_xiuxian SET stone=stone+1 WHERE user_id='seller';",
            'loser': "UPDATE user_xiuxian SET stone=stone+1 WHERE user_id='loser';",
            'auction_pending_items': "UPDATE auction_pending_items SET owner_id='other' WHERE id=NEW.id;",
            'auction_history': "UPDATE auction_history SET final_price=1 WHERE id=NEW.id;",
            'auction_current': 'INSERT INTO auction_current VALUES(OLD.id,OLD.item_id,OLD.name,OLD.start_price,OLD.current_price,OLD.seller_id,OLD.seller_name,OLD.bids,OLD.bid_times,OLD.is_system,OLD.last_bid_time);',
            'auction_sessions': "UPDATE auction_sessions SET status='active' WHERE session_id=NEW.session_id;",
            'auction_session_operations': "UPDATE auction_session_operations SET result='{}' WHERE operation_id=NEW.operation_id;",
        }[target] + " UPDATE user_xiuxian SET stone=1 WHERE user_id='winner';"
    with DatabaseUnitOfWork(fixture.database) as uow:
        uow.execute(f'CREATE TRIGGER reject_settlement {timing} {event} ON {table} {condition} BEGIN {body} END')


@pytest.mark.parametrize('callback', ('check_auction_end_job', 'recover_orphan_auction_on_startup'))
def test_rejected_task_retains_reason_and_retryable_ledger(settlement, callback):
    install_fault(settlement, 'auction_session_operations', 'ignore')
    clock = SimpleNamespace(now=lambda: datetime.fromtimestamp(300, tz=timezone.utc))
    start = AuctionSessionStartApplication(settlement.database, settlement.root / 'trade.db')
    app = AuctionSettlementApplication(settlement.database)
    before = snapshot(settlement)
    with patch.object(trade, 'runtime_clock', clock), \
            patch.object(trade, '_auction_session_service', return_value=start), \
            patch.object(trade, '_auction_query_application', return_value=AuctionQueryApplication(settlement.database)), \
            patch.object(trade, '_auction_settlement_application', return_value=app), \
            patch.object(trade.items, 'get_data_by_item_id', return_value={'type': '装备'}), \
            patch.object(trade.auction_config, 'get_auction_rules', return_value={'fee_rate': 0.1}):
        event = asyncio.run(fire(getattr(trade, callback)))
        rejected = 'auction_settlement_receipt_write_rejected' in str(event.exception)
        # Startup reconcile logs the rejection instead of aborting startup.
        assert event.code == (EVENT_JOB_EXECUTED if callback == 'recover_orphan_auction_on_startup' else EVENT_JOB_ERROR)
        assert rejected or callback == 'recover_orphan_auction_on_startup'
        assert snapshot(settlement) == before
        with DatabaseUnitOfWork(settlement.database) as uow:
            ledger = uow.query_one('SELECT status,result_json FROM operation_ledger')
            assert ledger['status'] == 'failed' and 'auction_settlement_receipt_write_rejected' in ledger['result_json']
            uow.execute("SELECT 1")
        clock.now = lambda: datetime.fromtimestamp(600, tz=timezone.utc)
        event = asyncio.run(fire(getattr(trade, callback)))
        assert event.code == EVENT_JOB_EXECUTED, str(event.exception)
        assert settlement.status() == 'settled' and settlement.stone('seller') == 810
        after = snapshot(settlement)
        asyncio.run(fire(getattr(trade, callback)))
        assert snapshot(settlement) == after


@pytest.mark.parametrize('full', (False, True))
def test_unsold_return_refusal_preserves_sellers_item(settlement, full):
    with DatabaseUnitOfWork(settlement.database) as uow:
        uow.execute("UPDATE auction_current SET bids='{}'")
    if full:
        settlement.give('seller', 1001, 99)
    target = 'auction_pending_items' if full else 'back'
    install_fault(settlement, target, 'ignore')
    before = snapshot(settlement)
    repository = AuctionSettlementSqlRepository(settlement.database, max_goods_num=99)
    result = repository.settle_active('settle', end_time=300, fee_rate=0.1, item_types={1001: '装备'})
    assert result.reason == f"auction_settlement_{'pending' if full else 'inventory'}_write_rejected"
    assert snapshot(settlement) == before
    with DatabaseUnitOfWork(settlement.database) as uow:
        uow.execute("SELECT 1")
    assert repository.settle_active('settle', end_time=300, fee_rate=0.1, item_types={1001: '装备'}).succeeded
    assert settlement.copies('seller', 1001) == (99 if full else 1)
    assert settlement.stone('seller') == 0
    assert len(settlement.pending()) == int(full)
    if full:
        assert settlement.pending()[0]['role'] == 'seller'


