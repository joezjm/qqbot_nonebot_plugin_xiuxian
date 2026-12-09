"""Auction jobs, durable state and bid windows share a controllable clock."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo
import pytest
from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from tests.test_guishi_schedule import trade, FixedClock
from nonebot_plugin_xiuxian_2.bootstrap import legacy
from nonebot_plugin_xiuxian_2.compatibility.legacy_jobs import _TARGETS
from nonebot_plugin_xiuxian_2.features.auction.domain import session_window
from nonebot_plugin_xiuxian_2.features.auction.application import AuctionBidApplication
from nonebot_plugin_xiuxian_2.features.auction.migrations import (
    apply_auction_settlement, apply_auction_bid_operations,
    apply_auction_player_queue, apply_auction_pending_delivery,
)
from nonebot_plugin_xiuxian_2.features.auction.query_application import AuctionQueryApplication
from nonebot_plugin_xiuxian_2.features.auction.session_start_application import AuctionSessionStartApplication
from nonebot_plugin_xiuxian_2.features.auction.settlement import AuctionSettlementApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
@pytest.fixture
def auction(tmp_path):
    game, market = tmp_path / 'game.db', tmp_path / 'trade.db'
    with DatabaseUnitOfWork(game) as uow:
        apply_platform_schema(uow)
        apply_auction_settlement(uow)
        apply_auction_bid_operations(uow)
        apply_auction_pending_delivery(uow)
        uow.execute("INSERT INTO user_xiuxian(user_id,user_name,stone) VALUES('buyer','buyer',1000)")
        pass
    with DatabaseUnitOfWork(market) as uow:
        apply_auction_player_queue(uow)
    clock = FixedClock(datetime(2026, 11, 17, 16, tzinfo=timezone.utc))
    start = AuctionSessionStartApplication(game, market, clock=clock)
    query = AuctionQueryApplication(game)
    config = {'enabled': True, 'duration_hours': 2, 'last_auto_start_date': ''}
    system = {'herb': {'id': 1001, 'start_price': 100}}
    def save(section, value, key):
        config[key] = value
    with patch.object(trade, 'runtime_clock', clock), \
            patch.object(trade, 'scheduler', SimpleNamespace(timezone=ZoneInfo('Asia/Shanghai'))), \
            patch.object(trade, '_auction_session_start_application', return_value=start), \
            patch.object(trade, '_auction_session_service', return_value=start), \
            patch.object(trade, '_auction_query_application', return_value=query), \
            patch.object(trade, '_auction_settlement_application', return_value=AuctionSettlementApplication(game)), \
            patch.object(trade.auction_config, 'get_system_items', return_value=system), \
            patch.object(trade.auction_config, 'get_auction_schedule', return_value=config), \
            patch.object(trade.auction_config, 'set_auction_config_value', side_effect=save), \
            patch.object(trade.items, 'get_data_by_item_id', return_value={'type': '药材'}):
        yield SimpleNamespace(game=game, market=market, clock=clock, start=start, query=query,
                              config=config, system=system, bid=AuctionBidApplication(game))
async def fire(callback):
    scheduler = AsyncIOScheduler(timezone='Asia/Shanghai')
    event = asyncio.get_running_loop().create_future()
    scheduler.add_listener(lambda value: event.set_result(value), EVENT_JOB_ERROR | EVENT_JOB_EXECUTED)
    scheduler.add_job(callback, 'date')
    scheduler.start()
    try:
        return await asyncio.wait_for(event, timeout=3)
    finally:
        scheduler.shutdown(wait=False)
        await asyncio.sleep(0)
def start_session(auction, operation='start'):
    return auction.start.start(operation, system_items_config=auction.system, duration_hours=2)
def test_live_job_registration_cron_and_startup_callback():
    bridge = trade.scheduler
    if hasattr(bridge, 'activate'):
        bridge.activate()
    scheduler = getattr(bridge, '_scheduler', bridge)
    for job_id, callback in (('auto_start_auction', 'auto_start_auction_job'),
                             ('check_auction_end', 'check_auction_end_job')):
        assert _TARGETS[job_id] == ('features.trade.presentation.trade_commands', callback)
        assert scheduler.get_job(job_id) is not None
    assert trade.recover_orphan_auction_on_startup in legacy.startup_callbacks()
    config = trade.auction_config.get_auction_schedule()
    boundary = datetime(2026, 11, 18, config['start_hour'], config['start_minute'], tzinfo=scheduler.timezone)
    trigger = scheduler.get_job('auto_start_auction').trigger
    assert trigger.get_next_fire_time(None, boundary - timedelta(microseconds=1)) == boundary
    assert trigger.get_next_fire_time(boundary, boundary) == boundary + timedelta(days=1)
    assert scheduler.get_job('check_auction_end').trigger.interval == timedelta(minutes=5)
def test_end_window_does_not_round_positive_fraction_down_to_expired():
    now = datetime(2026, 11, 17, tzinfo=timezone.utc)
    session = {'end_time': (now + timedelta(seconds=0.5)).timestamp()}
    assert session_window(session, now)['expired'] is False
    assert session_window(session, now + timedelta(seconds=0.5))['expired'] is True
@pytest.mark.parametrize('callback', ('check_auction_end_job', 'recover_orphan_auction_on_startup'))
def test_active_session_without_lots_does_not_report_success(auction, callback):
    result = start_session(auction)
    with DatabaseUnitOfWork(auction.game) as uow:
        uow.execute("SELECT 1")
    event = asyncio.run(fire(getattr(trade, callback)))
    if callback == 'recover_orphan_auction_on_startup':
        # Dirty auction data is logged and skipped: startup must not be aborted.
        assert event.code == EVENT_JOB_EXECUTED, str(event.exception)
    else:
        assert event.code == EVENT_JOB_ERROR and 'auction_items_missing' in str(event.exception)
        assert result.session_id in str(event.exception)
def test_startup_reconcile_failure_is_skipped_and_lifecycle_continues(auction):
    from nonebot_plugin_xiuxian_2.features.trade.auction_jobs import (
        get_auction_job_failure_count, reset_auction_job_failure_counts,
    )

    result = start_session(auction)
    with DatabaseUnitOfWork(auction.game) as uow:
        uow.execute("UPDATE auction_sessions SET status='broken'")
    reset_auction_job_failure_counts()
    with patch.object(legacy, '_startup', [trade.recover_orphan_auction_on_startup]), \
            patch.object(legacy, '_shutdown', []), patch.object(legacy, '_started', False):
        # The reconcile error is logged, not raised: the Bot still comes up.
        asyncio.run(legacy.run_legacy_startup())
        assert legacy._started is True
        assert get_auction_job_failure_count("startup_reconcile") == 1
        with DatabaseUnitOfWork(auction.game) as uow:
            uow.execute("UPDATE auction_sessions SET status='active'")
        asyncio.run(trade.recover_orphan_auction_on_startup())
        assert get_auction_job_failure_count("startup_reconcile") == 1
    assert auction.start.get_active_session()['session_id'] == result.session_id
@pytest.mark.parametrize('offset,expected', ((-0.5, 'bid'), (0, 'auction_expired'), (0.5, 'auction_expired')))
def test_bid_checks_durable_deadline_before_debit(auction, offset, expected):
    session = start_session(auction)
    lot = auction.query.get_current_auction()[0]
    outcome = auction.bid.place_bid(operation_id='bid', auction_id=lot['id'], bidder_id='buyer',
        bid_price=100, expected_price=100, expected_bids={}, bid_time=session.end_time + offset)
    assert outcome.data['status'] == expected
    with DatabaseUnitOfWork(auction.game, read_only=True) as uow:
        assert uow.query_one("SELECT stone FROM user_xiuxian")['stone'] == (900 if expected == 'bid' else 1000)
        assert uow.query_one('SELECT COUNT(*) AS n FROM auction_bid_operations')['n'] == (expected == 'bid')
@pytest.mark.parametrize('state,reason', (('future', 'auction_not_started'), ('missing', 'auction_session_missing'),
                                        ('text', 'auction_session_time_invalid'), ('infinite', 'auction_session_time_invalid'),
                                        ('invalid', 'auction_session_time_invalid')))
def test_bid_unusable_session_is_explicit_and_does_not_debit(auction, state, reason):
    session = start_session(auction)
    lot = auction.query.get_current_auction()[0]
    with DatabaseUnitOfWork(auction.game) as uow:
        if state == 'missing':
            uow.execute("SELECT 1")
        elif state == 'invalid':
            uow.execute('UPDATE auction_sessions SET end_time=start_time')
        elif state in {'text', 'infinite'}:
            uow.execute('UPDATE auction_sessions SET end_time=?', ('bad-time' if state == 'text' else float('inf'),))
    outcome = auction.bid.place_bid(operation_id='bid', auction_id=lot['id'], bidder_id='buyer',
        bid_price=100, expected_price=100, expected_bids={}, bid_time=session.start_time - 0.5)
    assert outcome.code == reason and outcome.data['reason'] == reason
    assert outcome.data['subject'] == (lot['id'] if state == 'missing' else session.session_id)
    with DatabaseUnitOfWork(auction.game, read_only=True) as uow:
        assert uow.query_one('SELECT stone FROM user_xiuxian')['stone'] == 1000
        assert uow.query_one('SELECT COUNT(*) AS n FROM auction_bid_operations')['n'] == 0