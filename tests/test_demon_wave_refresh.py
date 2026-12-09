import json
import importlib
from tests import mysql_client

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.world_events.application import DemonWaveRefreshApplication
from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
    DemonWaveRefreshService,
    STATE_FIELDS,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_demon_wave_refresh import (
    DemonWaveRefreshService as LegacyDemonWaveRefreshService,
)


def test_world_events_facade_uses_feature_application_for_wave_refresh():
    world_events = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.world_events.presentation.world_events_commands"
    )
    assert isinstance(world_events.demon_wave_refresh_application, DemonWaveRefreshApplication)
    assert not hasattr(world_events, "_demon_wave_refresh_service")
    assert DemonWaveRefreshService is LegacyDemonWaveRefreshService


def state():
    boss = {"wave": 1, "boss_hp": 0, "boss_max_hp": 1000}
    participant = {"realm": "练气境", "wave": 1, "damage": 100, "reward_multiplier": 1.0}
    return {
        "active": 1, "status": "active", "event_id": "event-1", "event_type": "demon_invasion",
        "name": "魔修入侵", "period": "2026-07-14", "manual": 0,
        "bosses": {"练气境": boss}, "participants": {"p1": participant}, "claimed": {},
        "started_at": "2026-07-14 18:00:00", "ends_at": "2026-07-14 22:00:00", "last_result": "",
    }


def create_db(path, snapshot):
    conn = mysql_client.connect(path)
    definitions = ",".join(f'"{field}" {"INTEGER" if field in {"active", "manual"} else "TEXT"}' for field in STATE_FIELDS)
    conn.execute("SELECT 1")
    values = [json.dumps(snapshot[field], ensure_ascii=False) if field in {"bosses", "participants", "claimed"} else snapshot[field] for field in STATE_FIELDS]
    conn.execute(f"INSERT INTO world_event_state VALUES ({','.join('?' for _ in range(14))})", ("global", *values))
    conn.commit()
    conn.close()


def test_real_refresh_entry_uses_feature_application():
    text = open('nonebot_plugin_xiuxian_2/features/world_events/presentation/world_events_commands.py', encoding="utf-8").read()
    body = text[text.index("def _refresh_defeated_demon_bosses"):text.index("@scheduler.scheduled_job", text.index("def _refresh_defeated_demon_bosses"))]
    assert "demon_wave_refresh_application.refresh(" in body
    assert "demon_wave_refresh_application.replay(" in body
    assert "DemonWaveRefreshService" not in text
    assert "_save_state(state)" not in body
