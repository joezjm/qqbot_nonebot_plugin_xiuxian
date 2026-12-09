from __future__ import annotations

import __future__
import ast
import asyncio
from contextvars import ContextVar
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.features.admin.application import AdminApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_admin_blackhouse_status import prepare_database
from nonebot_plugin_xiuxian_2.bootstrap.entrypoints import command_feature_identity


ROOT = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2'
ADMIN = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'


def _load_functions(path, names, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and node.name in names]
    assert {node.name for node in nodes} == set(names)
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    return namespace


@pytest.fixture
def application(tmp_path):
    database = tmp_path / "game.db"
    prepare_database(database)
    return AdminApplication(database)


def _facade(application):
    return _load_functions(ROOT / "adapters/nonebot/blackhouse.py", (
        "_application", "_normalize_user_id", "is_user_blackhoused",
        "is_users_blackhoused", "prime_user_blackhouse_status",
        "list_blackhoused_users", "ban_user", "unban_user",
    ), {
        "AdminApplication": AdminApplication,
        "get_paths": lambda: SimpleNamespace(game_db=application.database),
        "logger": Mock(), "uuid4": uuid4,
        "_PRIMED_STATUS": ContextVar("test_primed_blackhouse_status", default=None),
    })


def _route(application, *, lookup=None):
    admin = type("AdminMatcher", (), {"module_name": "plugin.xiuxian_admin"})
    game = type("GameMatcher", (), {"module_name": "plugin.xiuxian_base"})
    unregistered = type("UnregisteredMatcher", (), {"module_name": "other.plugin"})
    namespace = _load_functions(ROOT / "adapters/nonebot/matchers.py", (
        "_event_user_id", "_filter_blackhoused_matchers",
        "_matcher_exempt_command_disable", "_xiuxian_submodule_from_matcher",
    ), {
        "_MATCHER_ROUTES": {admin: object(), game: object()},
        "_COMMAND_SUBMODULES": {}, "_COMMAND_DISABLE_EXEMPT_SUBMODULE": "xiuxian_admin",
        "prime_user_blackhouse_status": lookup or _facade(application)["prime_user_blackhouse_status"],
        "is_users_blackhoused": _facade(application)["is_users_blackhoused"],
        "logger": Mock(),
        "command_feature_identity": command_feature_identity,
    })
    return namespace["_filter_blackhoused_matchers"], (admin, game, unregistered)


def _handler(application, name, *, message_id="request"):
    output = []

    async def assign_bot(**kwargs):
        return kwargs["bot"], None

    async def handle_send(bot, event, message):
        output.append(message)

    def find_user(field, value):
        with DatabaseUnitOfWork(application.database, read_only=True) as uow:
            return uow.query_one(
                f"SELECT user_id,user_name FROM user_xiuxian WHERE {field}=?", (value,)
            )

    namespace = _load_functions(ADMIN, (
        name, "_resolve_blackhouse_target", "_blackhouse_storage_error",
    ), {
        "re": re, "logger": Mock(), "CommandArg": lambda: None,
        "admin_application": application,
        "assign_bot": assign_bot, "handle_send": handle_send,
        "get_at_user_id": lambda args: args.at,
        "get_user_id": lambda event: event.get_user_id(),
        "_admin_operation_id": lambda event, action, uid: f"{message_id}:{action}:{uid}",
        "_sql_message": lambda: SimpleNamespace(
            get_user_info_with_id=lambda uid: find_user("user_id", uid),
            get_user_info_with_name=lambda name: find_user("user_name", name),
        ),
    })
    event = SimpleNamespace(get_user_id=lambda: "admin")

    def run(text="", *, at=None):
        args = SimpleNamespace(extract_plain_text=lambda: text, at=at)
        parameters = (object(), event) if name == "view_blackhouse_" else (object(), event, args)
        asyncio.run(namespace[name](*parameters))
        return output[-1]

    return run


