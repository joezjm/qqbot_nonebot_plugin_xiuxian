"""Real dispatch across auction startup, bidding, deadline and restart settlement."""
import asyncio
from contextlib import contextmanager, ExitStack
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from tests.parameter_cases_market import trade_module, FixedClock, herb
from tests.parameter_cases_guishi_return import integrity


@contextmanager
def setup(probe):
    from nonebot_plugin_xiuxian_2.features.auction.application import AuctionBidApplication
    from nonebot_plugin_xiuxian_2.features.auction.query_application import AuctionQueryApplication
    from nonebot_plugin_xiuxian_2.features.auction.session_start_application import AuctionSessionStartApplication
    from nonebot_plugin_xiuxian_2.features.auction.settlement import AuctionSettlementApplication
    from nonebot_plugin_xiuxian_2.compatibility.auction_bid_effects import LegacyAuctionBidEffects
    from nonebot_plugin_xiuxian_2.compatibility.auction_settlement_effects import LegacyAuctionSettlementEffects
    module = trade_module()
    clock = FixedClock(datetime(2026, 11, 17, 16, tzinfo=timezone.utc))
    paths = probe.context.paths
    start = AuctionSessionStartApplication(paths.game_db, paths.trade_db, clock=clock)
    query = AuctionQueryApplication(paths.game_db)
    bid = AuctionBidApplication(paths.game_db, effects=LegacyAuctionBidEffects(paths.player_db))
    settlement = AuctionSettlementApplication(paths.game_db, effects=LegacyAuctionSettlementEffects(paths.player_db))
    config = dict(module.auction_config.get_auction_schedule(), enabled=True, duration_hours=2, last_auto_start_date='')
    def save(section, value, key):
        config[key] = value
    with ExitStack() as stack:
        for name, value in (('runtime_clock', clock), ('_auction_session_start_application', lambda: start),
                            ('_auction_query_application', lambda: query), ('_auction_bid_application', lambda: bid),
                            ('_auction_settlement_application', lambda: settlement)):
            stack.enter_context(patch.object(module, name, value))
        stack.enter_context(patch.object(module.auction_config, 'get_system_items', return_value={}))
        stack.enter_context(patch.object(module.auction_config, 'get_auction_schedule', return_value=config))
        stack.enter_context(patch.object(module.auction_config, 'set_auction_config_value', side_effect=save))
        yield SimpleNamespace(module=module, clock=clock, start=start, query=query, config=config)


def assets(probe):
    game, market, player = probe.context.paths.game_db, probe.context.paths.trade_db, probe.context.paths.player_db
    return (probe.rows(game, 'SELECT user_id,stone FROM user_xiuxian ORDER BY user_id'),
            probe.rows(game, 'SELECT user_id,goods_id,goods_num,bind_num FROM back ORDER BY user_id,goods_id'),
            probe.rows(game, 'SELECT * FROM auction_current ORDER BY id'),
            probe.rows(game, 'SELECT * FROM auction_sessions ORDER BY session_id'),
            probe.rows(game, 'SELECT * FROM auction_history ORDER BY id'),
            probe.rows(game, 'SELECT * FROM auction_bid_operations ORDER BY operation_id'),
            probe.rows(game, 'SELECT * FROM auction_session_operations ORDER BY operation_id'),
            probe.rows(game, 'SELECT * FROM auction_pending_items ORDER BY id'),
            probe.rows(game, 'SELECT * FROM auction_pending_claim_operations ORDER BY operation_id'),
            probe.rows(game, 'SELECT * FROM auction_queue_operations ORDER BY operation_id'),
            probe.rows(game, 'SELECT * FROM domain_outbox ORDER BY event_id'),
            probe.rows(market, 'SELECT * FROM auction_player_upload ORDER BY user_id,item_id'),
            probe.rows(player, 'SELECT * FROM statistics ORDER BY user_id'))


async def fire(callback):
    from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    scheduler = AsyncIOScheduler(timezone='Asia/Shanghai')
    event = asyncio.get_running_loop().create_future()
    scheduler.add_listener(lambda result: event.set_result(result), EVENT_JOB_ERROR | EVENT_JOB_EXECUTED)
    scheduler.add_job(callback, 'date')
    scheduler.start()
    try:
        return await asyncio.wait_for(event, timeout=3)
    finally:
        scheduler.shutdown(wait=False)
        await asyncio.sleep(0)

