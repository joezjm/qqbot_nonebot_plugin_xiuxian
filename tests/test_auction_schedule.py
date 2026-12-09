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