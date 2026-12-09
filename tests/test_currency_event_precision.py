from concurrent.futures import ThreadPoolExecutor
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

import pytest
import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.core.errors import DomainError, OperationConflictError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, bind_sqlite_param
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity import service
from tests.test_activity_event_replay import _configure_activity


def snapshot(database):
    with mysql_client.connect(database) as conn:
        return list(conn.iterdump())


@pytest.fixture
def event_database(monkeypatch, tmp_path):
    database = tmp_path / 'game.db'
    _configure_activity(monkeypatch, database, [{
        'key': 'money-event', 'name': 'test', 'type': 'event_points',
        'event_rules': [{'event': 'work', 'points': 1}],
    }])
    return database


def balance(database):
    with DatabaseUnitOfWork(database, read_only=True) as uow:
        return tuple(as_int_like(v) for v in uow.query_one(
            "SELECT points,total_points FROM activity_point_balance WHERE user_id='u'").values())


def event(amount=1, event_id='reward'):
    return service.record_activity_event('u', 'work', amount, event_id=event_id,
                                         occurred_at='2026-11-12T10:00:00+08:00')


def load_tests(loader, suite, pattern):
    # Keep standalone unittest discovery compatible with the pytest cases.
    event_cases = [
        (test_large_event_reward_replay_and_payload_conflict, (value,))
        for value in (2**53 + 1, 2**63 - 1, 2**63 + 1, 10**45 + 123)
    ] + [
        (test_same_request_concurrent_reward_is_once_and_different_requests_accumulate, ()),
        (test_bad_balance_or_daily_log_refuses_with_zero_writes, (float(2**63), 'activity_points_precision_lost_real')),
        (test_bad_balance_or_daily_log_refuses_with_zero_writes, ('broken', 'activity_points_invalid_numeric_value')),
        (test_receipt_failure_rolls_back_reward_then_recovers, ()),
        (test_admin_adjustments_serialize_exact_read_modify_write, ()),
    ]
    for function, arguments in event_cases:
        def run(function=function, arguments=arguments):
            with tempfile.TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as monkeypatch:
                database = Path(directory) / 'game.db'
                _configure_activity(monkeypatch, database, [{
                    'key': 'money-event', 'name': 'test', 'type': 'event_points',
                    'event_rules': [{'event': 'work', 'points': 1}],
                }])
                function(database, *arguments)
        suite.addTest(unittest.FunctionTestCase(run, description=function.__name__ + repr(arguments)))
    for function in (test_admin_batch_large_progress_resume_and_bad_history_zero_write,
                     test_player_manager_integer_money_write_read_and_bad_input_zero_write):
        def run(function=function):
            with tempfile.TemporaryDirectory() as directory, pytest.MonkeyPatch.context() as monkeypatch:
                if function is test_player_manager_integer_money_write_read_and_bad_input_zero_write:
                    function(Path(directory), monkeypatch)
                else:
                    function(Path(directory))
        suite.addTest(unittest.FunctionTestCase(run, description=function.__name__))
    return suite
