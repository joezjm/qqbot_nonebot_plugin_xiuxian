"""Player queue handoff must never acknowledge missing inventory or receipts."""
from tests import mysql_client
from datetime import datetime, timezone
from types import SimpleNamespace
import pytest
from nonebot_plugin_xiuxian_2.features.auction.migrations import apply_auction_player_queue, apply_auction_queue_operations
from nonebot_plugin_xiuxian_2.features.auction.queue_application import AuctionQueueApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
@pytest.fixture
def queue(tmp_path):
    game, market = tmp_path / 'game.db', tmp_path / 'trade.db'
    with DatabaseUnitOfWork(game) as uow:
        pass
        uow.execute("INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,bind_num,state,create_time,update_time) VALUES('seller',1001,'herb','药材',3,1,0,'old','old')")
        apply_auction_queue_operations(uow)
    with DatabaseUnitOfWork(market) as uow:
        apply_auction_player_queue(uow)
    clock = SimpleNamespace(now=lambda: datetime(2026, 11, 18, tzinfo=timezone.utc))
    return SimpleNamespace(game=game, market=market, clock=clock,
                           app=AuctionQueueApplication(game, market, 99, clock=clock))
def snapshot(queue):
    with DatabaseUnitOfWork(queue.game, read_only=True) as uow:
        game = [uow.query_all(f'SELECT * FROM {table} ORDER BY rowid') for table in ('back', 'auction_queue_operations')]
    with DatabaseUnitOfWork(queue.market, read_only=True) as uow:
        return game, uow.query_all('SELECT * FROM auction_player_upload ORDER BY user_id,item_id')
def enqueue(queue, operation='enqueue'):
    return queue.app.enqueue(operation, 'seller', 1001, 'herb', 1000, 'seller', max_user_items=3)
def invoke(queue, action):
    return enqueue(queue) if action == 'enqueue' else queue.app.dequeue('dequeue', 'seller', 1001, '药材')
@pytest.mark.parametrize('action', ('enqueue', 'dequeue'))
@pytest.mark.parametrize('field,value,reason', (
    ('goods_num', 'broken', 'goods_num_invalid_numeric_value'),
    ('bind_num', 0.5, 'bind_num_invalid_numeric_value'),
    ('state', -1, 'auction_queue_inventory_invalid'),
    ('bind_num', 90, 'auction_queue_inventory_invalid'),
))
def test_invalid_inventory_is_specific_and_unchanged(queue, action, field, value, reason):
    if action == 'dequeue':
        assert enqueue(queue).succeeded
    with DatabaseUnitOfWork(queue.game) as uow:
        uow.execute(f'UPDATE back SET {field}=?', (value,))
    before = snapshot(queue)
    result = invoke(queue, action)
    assert result.reason == reason and result.subject == 'seller:1001'
    assert snapshot(queue) == before