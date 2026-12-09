"""Cancellation and scheduled expiry recover from rejected writes via real consumers."""
import asyncio
from datetime import datetime, timezone
from tests import mysql_client
from unittest.mock import patch

from tests.parameter_cases_guishi import setup, state as trade_state, statistics
from tests.parameter_cases_market import herb


def state(probe):
    return trade_state(probe) + (probe.rows(probe.context.paths.trade_db,
        'SELECT * FROM guishi_expired_order_operations ORDER BY operation_id'),)


def integrity(probe):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
    for path in (probe.context.paths.game_db, probe.context.paths.trade_db, probe.context.paths.player_db):
        with DatabaseUnitOfWork(path, read_only=True) as uow:
            assert uow.query_all('PRAGMA integrity_check') == [{'integrity_check': 'ok'}]


