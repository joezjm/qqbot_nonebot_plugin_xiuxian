import asyncio
import json
import importlib
from tests import mysql_client
from types import SimpleNamespace

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.world_events.application import DemonEventLifecycleApplication
from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
    DemonEventLifecycleService,
)
from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import STATE_FIELDS
from nonebot_plugin_xiuxian_2.compatibility.legacy_demon_event_lifecycle import (
    DemonEventLifecycleResult as LegacyDemonEventLifecycleResult,
    DemonEventLifecycleService as LegacyDemonEventLifecycleService,
)


def test_world_events_facade_uses_feature_application_not_legacy_service():
    world_events = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.world_events.presentation.world_events_commands"
    )
    assert hasattr(world_events.demon_event_lifecycle_application, "transition")
    assert not hasattr(world_events, "_demon_event_lifecycle_service")
    assert DemonEventLifecycleService is LegacyDemonEventLifecycleService


def test_legacy_event_lifecycle_result_and_service_keep_import_identity():
    from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
        DemonEventLifecycleResult,
    )

    assert DemonEventLifecycleService is LegacyDemonEventLifecycleService
    assert DemonEventLifecycleResult is LegacyDemonEventLifecycleResult


def idle():
    return {field: ({} if field in {"bosses", "participants", "claimed"} else 0 if field in {"active", "manual"} else "") for field in STATE_FIELDS}


def active(event_id="event-1", manual=0):
    value = idle()
    value.update({"active": 1, "status": "active", "event_id": event_id, "event_type": "demon_invasion", "name": "魔修入侵", "period": "2026-07-14", "manual": manual, "bosses": {"练气境": {"wave": 1}}, "started_at": "18:00", "ends_at": "22:00"})
    return value


def create_db(path, snapshot):
    conn = mysql_client.connect(path)
    definitions = ",".join(f'"{field}" {"INTEGER" if field in {"active", "manual"} else "TEXT"}' for field in STATE_FIELDS)
    conn.execute("SELECT 1")
    if snapshot is not None:
        values = [json.dumps(snapshot[field], ensure_ascii=False) if field in {"bosses", "participants", "claimed"} else snapshot[field] for field in STATE_FIELDS]
        conn.execute(f"INSERT INTO world_event_state VALUES ({','.join('?' for _ in range(14))})", ("global", *values))
    conn.commit(); conn.close()


def test_real_auto_and_manual_entries_share_lifecycle_service():
    text = open('nonebot_plugin_xiuxian_2/features/world_events/presentation/world_events_commands.py', encoding="utf-8").read()
    for start, end in [
        ("def _start_auto_demon_invasion", "def _finish_auto_demon_invasion"),
        ("def _finish_auto_demon_invasion", "def _refresh_defeated_demon_bosses"),
        ("async def start_demon_invasion_", "async def start_spirit_vein_"),
        ("async def close_world_event_", "async def close_spirit_vein_"),
    ]:
        body = text[text.index(start):text.index(end, text.index(start))]
        assert "demon_event_lifecycle_application." in body
        assert "DemonEventLifecycleService" not in text
        assert "_save_state(state)" not in body


def test_manual_finish_replay_skips_transition(monkeypatch):
    from nonebot.exception import FinishedException

    world_events = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.world_events.presentation.world_events_commands"
    )
    finished = active(manual=1)
    finished.update({"active": 0, "status": "finished"})
    replayed = LegacyDemonEventLifecycleResult(
        status="applied", action="manual_finish", state=finished
    )

    class ReplayOnlyApplication:
        def replay(self, operation_id):
            assert operation_id == "demon-lifecycle:manual-finish:message-1"
            return replayed

        def transition(self, *args, **kwargs):
            pytest.fail("replayed lifecycle operation must not transition again")

    async def assign_bot(*, bot, event):
        return bot, None

    async def handle_send(*args, **kwargs):
        return None

    monkeypatch.setattr(
        world_events, "demon_event_lifecycle_application", ReplayOnlyApplication()
    )
    monkeypatch.setattr(world_events, "_load_state", lambda: active())
    monkeypatch.setattr(world_events, "assign_bot", assign_bot)
    monkeypatch.setattr(world_events, "handle_send", handle_send)

    with pytest.raises(FinishedException):
        asyncio.run(
            world_events.close_world_event_(
                object(), SimpleNamespace(message_id="message-1", id="")
            )
        )
