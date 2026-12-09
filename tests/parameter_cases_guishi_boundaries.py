"""Bounded real-dispatch coverage for Guishi amounts, orders and rollback."""
from unittest.mock import patch

from tests.parameter_cases_guishi import setup, state, statistics
from tests.parameter_cases_market import herb


def transfer_state(probe):
    return state(probe) + tuple(probe.rows(probe.context.paths.game_db, sql) for sql in (
        "SELECT user_id,stone FROM user_xiuxian ORDER BY user_id",
        "SELECT * FROM trade_guishi_deposit_operations ORDER BY operation_id",
        "SELECT * FROM trade_guishi_withdraw_operations ORDER BY operation_id",
    ))


def balances(probe):
    return (
        probe.rows(probe.context.paths.game_db, "SELECT stone FROM user_xiuxian WHERE user_id='900001'")[0][0],
        probe.rows(probe.context.paths.trade_db, "SELECT stored_stone FROM guishi_info WHERE user_id='900001'")[0][0],
    )

