from __future__ import annotations
import json
from tests import mysql_client
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.bank.clock import reset_bank_clock, set_bank_clock
from nonebot_plugin_xiuxian_2.features.bank.command_application import BankCommandApplication
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
NOW = datetime(2026, 10, 7, 12, tzinfo=timezone.utc)
SAVED_AT = datetime(2026, 10, 7, 10, tzinfo=timezone.utc).isoformat()
@pytest.fixture
def command(tmp_path):
    database = tmp_path / "game.db"
    with DatabaseUnitOfWork(database) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('u',1000)")
        apply_bank_accounts(uow)
        uow.execute("INSERT INTO bank_accounts VALUES('u',100,'1',?)", (SAVED_AT,))
    levels = {
        "1": {"savemax": 10000, "interest": 0.1, "levelup": 100},
        "2": {"savemax": 20000, "interest": 0.2, "levelup": 0},
    }
    return BankCommandApplication(database, levels, clock=SimpleNamespace(now=lambda: NOW))
def rows(command, sql, values=()):
    with DatabaseUnitOfWork(command.database, read_only=True) as uow:
        return uow.query_all(sql, values)
@pytest.mark.parametrize("mode,argument", [("存灵石", "9" * 5000), ("取灵石", "-1"), ("存灵石", "0"), ("信息", "extra"), (None, "garbage")])
def test_invalid_arguments_are_bounded_and_do_not_open_a_database(tmp_path, mode, argument):
    database = tmp_path / "absent.db"
    result = BankCommandApplication(database, {}).execute(operation_id="bad", user_id="u", mode=mode, argument=argument)
    assert result["status"] == "invalid_argument"
    assert not database.exists()