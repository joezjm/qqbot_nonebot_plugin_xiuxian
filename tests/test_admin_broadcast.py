from __future__ import annotations

import __future__
import ast
import asyncio
import itertools
import re
from datetime import datetime
from html import unescape
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import quote, unquote

import tests  # Establish isolated paths before importing plugin modules.
import pytest

from nonebot_plugin_xiuxian_2.features.admin.broadcast_application import AdminBroadcastApplication
from nonebot_plugin_xiuxian_2.features.admin.broadcast_history_repository import AdminBroadcastHistoryRepository
from nonebot_plugin_xiuxian_2.features.admin.broadcast_repository import AdminBroadcastRepository, adapter_family
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.messaging.models import SendRequest, SendResult


ROOT = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2'
ADMIN = (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
NOW = datetime(2026, 10, 7, 12)
START_HANDLERS = ("group_broadcast_cmd_", "private_broadcast_cmd_", "global_broadcast_cmd_")
HANDLERS = START_HANDLERS + ("view_broadcast_cmd_", "cancel_broadcast_cmd_", "clear_broadcast_cmd_")


def _load(path, names, namespace):
    nodes = [node for node in ast.parse(path.read_text(encoding="utf-8")).body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and (names is None or node.name in names)]
    if names is not None:
        assert {node.name for node in nodes} == set(names)
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec",
                 flags=__future__.annotations.compiler_flag), namespace)
    return namespace


class Args(str):
    def extract_plain_text(self):
        return str(self)


def _bot(adapter="QQ", bot_id="bot-a"):
    return SimpleNamespace(adapter=SimpleNamespace(get_name=lambda: adapter),
                           self_id=bot_id, call_api=AsyncMock())


@pytest.fixture
def runtime(tmp_path):
    database = tmp_path / "message.db"
    with DatabaseUnitOfWork(database) as uow:
        pass
    sequence = itertools.count(1)
    repository = AdminBroadcastRepository(now=lambda: NOW, id_factory=lambda: f"BC{next(sequence):08d}")
    config = SimpleNamespace(markdown_status=False)
    delivery = SimpleNamespace(send=AsyncMock(return_value=SendResult("out", None, {})))
    namespace = _load((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/adapters/nonebot/broadcast.py', None, {
        "asyncio": asyncio, "datetime": datetime, "logger": Mock(),
        "AdminBroadcastHistoryRepository": AdminBroadcastHistoryRepository,
        "adapter_family": adapter_family,
        "get_paths": lambda: SimpleNamespace(message_db=database),
        "SendRequest": SendRequest, "delivery_service": delivery,
        "XiuConfig": lambda: config,
        "MessageSegment": SimpleNamespace(markdown=lambda bot, content: ("markdown", content)),
        "get_chat_scene": lambda event: event.scene,
        "get_group_id": lambda event: getattr(event, "group_id", ""),
        "get_user_id": lambda event: getattr(event, "user_id", ""),
    })
    app = AdminBroadcastApplication(repository, history=namespace["_history_targets"],
                                    sender=namespace["_send_broadcast_to_target"])
    namespace["_broadcast_application"] = app

    def insert(*, adapter="QQ", bot_id="bot-a", scene="group", target="100", message_id="reply"):
        with DatabaseUnitOfWork(database) as uow:
            uow.execute("INSERT INTO messages(adapter,bot_id,direction,scene,group_id,user_id,message_id,created_at) "
                        "VALUES(?,?,'recv',?,?,?,?,?)",
                        (adapter, bot_id, scene, target, target, message_id, "2026-10-07 11:59:30"))

    return SimpleNamespace(namespace=namespace, app=app, repository=repository, config=config,
                           database=database, delivery=delivery, insert=insert, bot=_bot())


def _handler(runtime, name, raw=""):
    outputs = []

    async def send(bot, event, message):
        outputs.append(message)

    namespace = dict(runtime.namespace, re=re, unescape=unescape, quote=quote, unquote=unquote,
                     assign_bot=AsyncMock(return_value=(runtime.bot, None)),
                     handle_send=send, CommandArg=lambda: None)
    _load((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_helpers.py', (
        "parse_broadcast_duration_and_content", "parse_clear_broadcast_kind", "fix_mqqapi_inlinecmd_links",
    ), namespace)
    _load(ADMIN, (name,), namespace)
    parameters = (runtime.bot, object())
    if name != "view_broadcast_cmd_":
        parameters += (Args(raw),)
    asyncio.run(namespace[name](*parameters))
    assert len(outputs) == 1
    return outputs[0]


@pytest.mark.parametrize("action", ["cancel_broadcast", "clear_broadcast"])
def test_facade_stop_during_initial_send_reports_inflight_and_stops_next_target(runtime, action):
    runtime.insert(target="100")
    runtime.insert(target="200")

    async def deliver(bot, request):
        task_id = runtime.app.status()[0]["id"]
        args = (task_id,) if action == "cancel_broadcast" else ()
        message = runtime.namespace[action](*args)
        assert "\u65e0\u6cd5\u64a4\u56de" in message
        return SendResult("out", None, {})

    runtime.delivery.send.side_effect = deliver
    message = asyncio.run(runtime.namespace["start_broadcast"](runtime.bot, "global", "notice"))
    assert runtime.delivery.send.await_count == 1
    assert "\u5df2\u505c\u6b62" in message


@pytest.mark.parametrize("name", START_HANDLERS)
@pytest.mark.parametrize("duration", ["9" * 5000, "999999999999"])
def test_handlers_reject_extreme_duration_without_creating_task(runtime, name, duration):
    message = _handler(runtime, name, duration + "\u5929 notice")
    assert "\u65f6\u95f4\u65e0\u6548" in message
    assert runtime.app.status() == []
    runtime.delivery.send.assert_not_awaited()


@pytest.mark.parametrize("handler,method", [
    ("view_broadcast_cmd_", "status"), ("cancel_broadcast_cmd_", "cancel"),
    ("clear_broadcast_cmd_", "clear"),
])
def test_state_handler_failure_has_explicit_safe_reply(runtime, monkeypatch, handler, method):
    monkeypatch.setattr(runtime.app, method, Mock(side_effect=RuntimeError("sensitive-state-error")))
    message = _handler(runtime, handler, "BC123")
    assert "\u5931\u8d25" in message and "sensitive-state-error" not in message


def test_six_broadcast_matchers_remain_superuser_only():
    tree = ast.parse(ADMIN.read_text(encoding="utf-8"))
    matchers = {name.removesuffix("_") for name in HANDLERS}
    found = set()
    for node in tree.body:
        if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call):
            continue
        names = {target.id for target in node.targets if isinstance(target, ast.Name)} & matchers
        if names:
            permissions = [keyword.value for keyword in node.value.keywords if keyword.arg == "permission"]
            assert len(permissions) == 1 and ast.unparse(permissions[0]) == "SUPERUSER"
            found.update(names)
    assert found == matchers
