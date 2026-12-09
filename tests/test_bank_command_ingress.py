from __future__ import annotations
import __future__
import ast
import asyncio
from tests import mysql_client
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import tests  # Establish isolated paths before importing plugin modules.
import pytest
from nonebot_plugin_xiuxian_2.core.errors import ConflictError, DomainError
from nonebot_plugin_xiuxian_2.adapters.nonebot.command_guard import failure_reply, report_exception
from nonebot_plugin_xiuxian_2.features.bank.account_application import BankDepositApplication
from nonebot_plugin_xiuxian_2.features.bank.account_info_application import BankAccountInfoApplication
from nonebot_plugin_xiuxian_2.features.bank.account_interest_application import BankInterestApplication
from nonebot_plugin_xiuxian_2.features.bank.account_upgrade_application import BankUpgradeApplication
from nonebot_plugin_xiuxian_2.features.bank.account_withdrawal_application import BankWithdrawalApplication
from nonebot_plugin_xiuxian_2.features.bank.command_application import BankCommandApplication
from nonebot_plugin_xiuxian_2.features.bank.command_replies import render_bank_reply
from nonebot_plugin_xiuxian_2.features.bank.migrations import apply_bank_accounts
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
FACADE = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/bank/presentation/bank_commands.py'
NOW = datetime(2026, 10, 7, 12)
DEPOSIT = "\u5b58\u7075\u77f3"
WITHDRAW = "\u53d6\u7075\u77f3"
UPGRADE = "\u5347\u7ea7\u4f1a\u5458"
INTEREST = "\u7ed3\u7b97"
INFO = "\u4fe1\u606f"
SUCCESS = "\u6210\u529f"
REPLAY = "\u5df2\u7ecf\u5904\u7406"
def _query(database, sql, parameters=()):
    with mysql_client.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True) as connection:
        return connection.execute(sql, parameters).fetchall()
def _context(tmp_path, *, account=True):
    database = tmp_path / "game.db"
    with DatabaseUnitOfWork(database) as uow:
        uow.execute("INSERT INTO user_xiuxian VALUES('u',1000)")
        apply_bank_accounts(uow)
        if account:
            uow.execute("INSERT INTO bank_accounts VALUES('u',100,'1','2026-10-07 10:00:00')")
    levels = {
        "1": {"level": "L1", "savemax": 10000, "levelup": 50, "interest": 0.01},
        "2": {"level": "L2", "savemax": 20000, "levelup": 100, "interest": 0.02},
    }
    clock = SimpleNamespace(now=lambda: NOW)
    return SimpleNamespace(database=database, levels=levels, clock=clock,
                           application=BankCommandApplication(database, levels, clock=clock))
def _state(context):
    return (
        _query(context.database, "SELECT user_id,stone FROM user_xiuxian ORDER BY user_id"),
        _query(context.database, "SELECT user_id,saved_stone,bank_level,updated_at FROM bank_accounts ORDER BY user_id"),
        _query(context.database, "SELECT * FROM bank_account_operations ORDER BY operation_id"),
    )
class _Finished(Exception):
    pass
def _handler(context):
    messages = []
    help_messages = []
    ids = SimpleNamespace(new_id=Mock(return_value="fresh-id"))
    async def assign_bot(**kwargs):
        return kwargs["bot"], None
    async def send(bot, event, message, **kwargs):
        messages.append((message, kwargs))
    async def send_help(bot, event, message, **kwargs):
        help_messages.append((message, kwargs))
    async def finish():
        raise _Finished
    namespace = {
        "DomainError": DomainError,
        "failure_reply": failure_reply,
        "report_exception": report_exception,
        "assign_bot": assign_bot, "check_user": lambda event: (True, {"user_id": "u"}, ""),
        "handle_send": send, "send_help_message": send_help,
        "bank": SimpleNamespace(finish=finish), "bank_command_application": context.application,
        "render_bank_reply": render_bank_reply, "BANKLEVEL": context.levels,
        "runtime_ids": ids, "logger": Mock(), "ConflictError": ConflictError,
        "RegexGroup": lambda: None, "__bank_help__": "bank help",
    }
    tree = ast.parse(FACADE.read_text(encoding="utf-8"))
    handler = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "bank_")
    handler.decorator_list = []
    exec(compile(ast.Module(body=[handler], type_ignores=[]), str(FACADE), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    def run(mode, argument="", *, event_id="event", fallback_id=""):
        messages.clear()
        help_messages.clear()
        event = SimpleNamespace(message_id=event_id, id=fallback_id, get_user_id=lambda: "u")
        try:
            asyncio.run(namespace["bank_"](SimpleNamespace(self_id="bot"), event, (mode, argument)))
        except _Finished:
            pass
        assert len(messages) + len(help_messages) == 1
        return (messages or help_messages)[0][0]
    return SimpleNamespace(run=run, namespace=namespace, messages=messages,
                           help_messages=help_messages, ids=ids)
@pytest.mark.parametrize("action", ["deposit", "withdrawal", "upgrade", "interest"])
@pytest.mark.parametrize("status", ["stone_insufficient", "operation_conflict", "state_changed", "needs_reconcile", "receipt_invalid", "schema_missing"])
def test_presenter_rejects_without_reading_success_only_fields(action, status):
    message = render_bank_reply({"action": action, "status": status}, {})
    assert SUCCESS not in message