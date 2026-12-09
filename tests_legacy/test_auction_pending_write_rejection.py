"""A claim commits inventory, pending marks and its receipt together."""
from tests import mysql_client
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from tests.test_auction_pending_claim import PendingClaimFixture
from nonebot_plugin_xiuxian_2.features.auction.pending import AuctionPendingApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


TARGETS = (
    ('back', 'INSERT', 'auction_claim_inventory_write_rejected', 'buyer:1001'),
    ('auction_pending_items', 'UPDATE', 'auction_claim_pending_write_rejected', 'sale'),
    ('auction_pending_claim_operations', 'INSERT', 'auction_claim_receipt_write_rejected', 'claim'),
)


@pytest.fixture
def pending(tmp_path):
    fixture = PendingClaimFixture(tmp_path)
    fixture.park(auction_id='sale', owner_id='buyer')
    return fixture


def snapshot(fixture):
    with DatabaseUnitOfWork(fixture.database, read_only=True) as uow:
        return [uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in (
            'back', 'auction_pending_items', 'auction_pending_claim_operations')]


def claim(fixture, operation='claim'):
    clock = SimpleNamespace(now=lambda: datetime(2026, 11, 18, 2, tzinfo=timezone.utc))
    return AuctionPendingApplication(fixture.database, max_goods_num=10, clock=clock).claim(
        operation_id=operation, user_id='buyer')


@pytest.mark.parametrize('quantity,bound,reason', (
    (-1, 0, 'auction_claim_inventory_invalid'),
    (1, 2, 'auction_claim_inventory_invalid'),
    ('bad', 0, 'goods_num_invalid_numeric_value'),
))
def test_invalid_inventory_keeps_specific_reason_and_pending(pending, quantity, bound, reason):
    pending.give('buyer', 1001, 1)
    with DatabaseUnitOfWork(pending.database) as uow:
        uow.execute('UPDATE back SET goods_num=?,bind_num=?', (quantity, bound))
    before = snapshot(pending)
    result = claim(pending)
    assert result.reason == reason and result.subject == 'buyer:1001'
    assert snapshot(pending) == before


