"""Bid handoffs must preserve funds, snapshots and retryable causes."""
from tests import mysql_client
from unittest.mock import patch
import pytest
from nonebot_plugin_xiuxian_2.features.auction.bid_repository import AuctionBidSqlRepository
from nonebot_plugin_xiuxian_2.features.auction.migrations import apply_auction_bid_operations, apply_auction_settlement
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.auction.application import AuctionBidApplication
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.result import OperationOutcome
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
@pytest.fixture
def database(tmp_path):
    path = tmp_path / 'bid.db'
    with DatabaseUnitOfWork(path) as uow:
        uow.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('buyer',500),('previous',50),('seller',0)")
        uow.execute('CREATE TABLE audit(trace TEXT)')
        apply_auction_settlement(uow)
        apply_auction_bid_operations(uow)
        apply_platform_schema(uow)
        uow.execute("INSERT INTO auction_sessions(session_id,status,start_time,end_time,items_count,start_operation_id) "
                    "VALUES('session','active',1,100,1,'start')")
        uow.execute("INSERT INTO auction_current(id,item_id,name,start_price,current_price,seller_id,seller_name,bids,bid_times,last_bid_time) "
                    "VALUES('lot',1001,'herb',100,200,'seller','seller',?, '{}',1)", ('{"previous": 200}',))
    return path
def snapshot(database):
    with DatabaseUnitOfWork(database, read_only=True) as uow:
        return [uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in
                ('user_xiuxian', 'auction_current', 'auction_bid_operations', 'audit')]
def bid(database):
    return AuctionBidSqlRepository(database).place_auction_bid('operation', 'lot', 'buyer', 300, 200, {'previous': 200}, 2)
@pytest.mark.parametrize('user', ('buyer', 'previous'))
@pytest.mark.parametrize('amount,reason', (('broken', 'stone_invalid_numeric_value'), (-1, 'auction_bid_balance_invalid')))
def test_bad_balances_keep_specific_reason_without_debit(database, user, amount, reason):
    with DatabaseUnitOfWork(database) as uow:
        uow.execute('UPDATE user_xiuxian SET stone=? WHERE user_id=?', (amount, user))
    before = snapshot(database)
    result = bid(database)
    assert result.reason == reason and result.subject == user and snapshot(database) == before
def request(app):
    return app.place_bid(operation_id='operation', auction_id='lot', bidder_id='buyer', bid_price=300,
                         expected_price=200, expected_bids={'previous': 200}, bid_time=2)