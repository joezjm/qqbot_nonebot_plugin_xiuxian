from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from tests.test_admin_broadcast import ROOT, _bot, _load, runtime


class PrivateEvent(SimpleNamespace):
    pass


class GroupEvent(SimpleNamespace):
    pass


class IgnoredMessage(Exception):
    pass


def _event(scene):
    event_type = PrivateEvent if scene == "private" else GroupEvent
    return event_type(scene=scene, group_id="ingress-group", user_id="ingress-user",
                      message_id="ingress-reply")


def _ingress(runtime, **settings):
    patch_port = AsyncMock(wraps=runtime.namespace["auto_patch_broadcast_for_event"])
    namespace = dict(
        runtime.namespace,
        PrivateMessageEvent=PrivateEvent,
        GroupMessageEvent=GroupEvent,
        IgnoredException=IgnoredMessage,
        is_lifecycle_event=lambda event: False,
        _is_other_bot_at_message=lambda bot, event: False,
        _is_leading_other_user_at_without_self=lambda bot, event: False,
        _normalize_qq_group_at_message=lambda bot, event: False,
        _check_command_ingress_rate_limit=AsyncMock(),
        patch_context=lambda bot, event: (bot, event),
        auto_patch_broadcast_for_event=patch_port,
        put_bot=["bot-a"],
        shield_private=False,
        shield_group=[],
        response_group=False,
    )
    namespace.update(settings)
    _load(ROOT / "adapters/nonebot/events.py", ("do_something",), namespace)
    return namespace, patch_port


