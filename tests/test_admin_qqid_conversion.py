from __future__ import annotations

import __future__
import ast
import asyncio
from tests import mysql_client
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.features.admin.application import AdminApplication
from nonebot_plugin_xiuxian_2.features.admin.id_swap_repository import DATABASE_ORDER
from nonebot_plugin_xiuxian_2.features.admin.id_update_repository import AdminIdUpdateSqlRepository
from nonebot_plugin_xiuxian_2.features.admin.migrations import apply_admin_qqid_batch
from nonebot_plugin_xiuxian_2.features.admin.qqid_application import AdminQqidApplication
from nonebot_plugin_xiuxian_2.features.admin.qqid_batch_repository import AdminQqidBatchRepository
from nonebot_plugin_xiuxian_2.features.admin.qqid_candidate_repository import AdminQqidCandidateRepository
from tests import test_admin_id_update_repository as id_update_fixtures
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


ROOT = Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
ADMIN = ROOT / "features/admin/presentation/admin_commands.py"
COMPAT = ROOT / "infrastructure/database/id_migration.py"


def _functions(path, namespace, names):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names]
    assert {node.name for node in nodes} == set(names)
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    return namespace


def _stack(databases, players, *, resolve_id=None, writer_type=AdminIdUpdateSqlRepository):
    resolver = resolve_id if resolve_id is not None else Mock(
        side_effect={"u1": "u3", "u2": "u2"}.__getitem__
    )
    invalidate = Mock()
    writer = writer_type(databases, players, invalidate_user_id_cache=invalidate)
    admin = AdminApplication(databases["game_db"], id_update_repository=writer)
    candidates = AdminQqidCandidateRepository(databases)
    batches = AdminQqidBatchRepository(databases["game_db"])
    application = AdminQqidApplication(candidates, batches, admin, resolve_id=resolver)
    return SimpleNamespace(
        databases=databases, players=players, resolver=resolver, writer=writer,
        admin=admin, candidates=candidates, batches=batches, application=application,
        invalidate=invalidate,
    )


def _context(tmp_path, *, batch_migrated=True, **kwargs):
    databases = id_update_fixtures._databases(tmp_path)
    if batch_migrated:
        with DatabaseUnitOfWork(databases["game_db"]) as uow:
            apply_admin_qqid_batch(uow)
    players = tmp_path / "players"
    (players / "u1").mkdir(parents=True)
    (players / "u1" / "marker").write_text("profile", encoding="utf-8")
    return _stack(databases, players, **kwargs)


def _values(context, key, query):
    return id_update_fixtures._values(context.databases[key], query)


def _tables(context):
    return {key: _values(context, key, "SELECT name,sql FROM sqlite_master ORDER BY name")
            for key in DATABASE_ORDER if context.databases[key].exists()}


def _assert_migrated(context, *, second="u2", receipt_count=1):
    assert _values(context, "game_db", "SELECT user_id FROM user_xiuxian ORDER BY name") == [
        ("u3",), (second,),
    ]
    assert _values(context, "game_db", "SELECT sect_owner FROM player_data") == [("u3",)]
    for key in ("impart_db", "trade_db"):
        assert _values(context, key, "SELECT user_id FROM user_xiuxian ORDER BY rowid") == [
            ("u3",), (second,),
        ]
    assert _values(context, "player_db", "SELECT * FROM user_xiuxian") == [
        ("u3", "u3", "u3", "u3", "u3"),
    ]
    assert (context.players / "u3" / "marker").read_text(encoding="utf-8") == "profile"
    assert not (context.players / "u1").exists()
    for key in DATABASE_ORDER:
        assert _values(context, key, "SELECT COUNT(*) FROM admin_id_update_step_receipts") == [
            (receipt_count,),
        ]


def _compat(application=None):
    forbidden = Mock(side_effect=AssertionError("legacy write path must not execute"))
    return _functions(COMPAT, {
        "__package__": "nonebot_plugin_xiuxian_2.infrastructure.database",
        "_qqid_application": application, "AdminQqidApplication": AdminQqidApplication,
        "logger": Mock(), "_ensure_id_target_columns_text": forbidden,
        "_collect_all_candidate_ids": forbidden, "_update_ids": forbidden,
    }, {"configure_qqid_application", "migrate_user_id_to_openid"})


class _Finished(Exception):
    pass


def _handler(application, *, gsk_link="configured", message_id="qqid-event"):
    messages, thread_calls = [], []

    async def assign_bot(**kwargs):
        return kwargs["bot"], None

    async def send(bot, event, message, **kwargs):
        messages.append(message)

    async def finish():
        raise _Finished

    async def to_thread(function, *args, **kwargs):
        thread_calls.append((function, args, kwargs))
        return await asyncio.to_thread(function, *args, **kwargs)

    namespace = _functions(ADMIN, {
        "admin_qqid_application": application, "AdminQqidApplication": AdminQqidApplication,
        "assign_bot": assign_bot, "handle_send": send,
        "asyncio": SimpleNamespace(to_thread=to_thread), "logger": Mock(),
        "XiuConfig": lambda: SimpleNamespace(gsk_link=gsk_link),
        "migrate_qqid_cmd": SimpleNamespace(finish=finish),
    }, {"migrate_qqid_cmd_", "_admin_operation_id"})
    event = SimpleNamespace(message_id=message_id, get_user_id=lambda: "admin-1")
    try:
        asyncio.run(namespace["migrate_qqid_cmd_"](object(), event))
    except _Finished:
        pass
    return messages, thread_calls


def test_real_command_registration_retains_superuser_permission():
    tree = ast.parse(ADMIN.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body if isinstance(node, ast.Assign)
             and any(isinstance(target, ast.Name) and target.id == "migrate_qqid_cmd" for target in node.targets)]
    assert len(nodes) == 1
    permission = object()
    registration = Mock()
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(ADMIN), "exec"), {
        "on_command": registration, "SUPERUSER": permission,
    })
    registration.assert_called_once_with("\u8f6c\u6362QQID", permission=permission, priority=5, block=True)


def test_qqid_batch_startup_migration_is_registered_for_game_database_only():
    migrations = build_migrations()
    assert len([migration for migration in migrations if migration.version == "legacy.admin.008"]) == 1
    for key in DATABASE_ORDER:
        selected = [migration for migration in migrations_for_database(migrations, key)
                    if migration.version == "legacy.admin.008"]
        assert len(selected) == (1 if key == "game_db" else 0)
