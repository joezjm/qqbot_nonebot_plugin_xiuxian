from __future__ import annotations

import json
import importlib
from tests import mysql_client
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
    STATE_FIELDS,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_spirit_vein_lifecycle import (
    SpiritVeinLifecycleResult as LegacySpiritVeinLifecycleResult,
    SpiritVeinLifecycleService as LegacySpiritVeinLifecycleService,
)
from nonebot_plugin_xiuxian_2.features.world_events.application import (
    SpiritVeinLifecycleApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
    MigrationRunner,
)
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
    SpiritVeinLifecycleService,
)


def test_world_events_facade_uses_spirit_vein_feature_application():
    world_events = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.world_events.presentation.world_events_commands"
    )
    assert isinstance(
        world_events.spirit_vein_lifecycle_application,
        SpiritVeinLifecycleApplication,
    )
    assert not hasattr(world_events, "_spirit_vein_lifecycle_service")
    assert SpiritVeinLifecycleService is LegacySpiritVeinLifecycleService


def test_legacy_lifecycle_imports_keep_identity():
    from nonebot_plugin_xiuxian_2.features.world_events.transaction_service import (
        SpiritVeinLifecycleResult,
    )

    assert SpiritVeinLifecycleService is LegacySpiritVeinLifecycleService
    assert SpiritVeinLifecycleResult is LegacySpiritVeinLifecycleResult


def idle():
    state = {
        field: (
            {}
            if field in {"bosses", "participants", "claimed"}
            else 0
            if field in {"active", "manual"}
            else ""
        )
        for field in STATE_FIELDS
    }
    state.update({"status": "idle", "event_type": "spirit_vein", "name": "天降灵脉"})
    return state


def active(event_id="spirit_vein:202607140830", manual=0):
    state = idle()
    state.update(
        {
            "active": 1,
            "status": "active",
            "event_id": event_id,
            "period": "2026-07-14",
            "manual": manual,
            "started_at": "2026-07-14 08:30:00",
            "ends_at": "2026-07-14 09:30:00",
            "last_result": "started",
        }
    )
    return state


def create_db(path, snapshot):
    with mysql_client.connect(path) as conn:
        definitions = ",".join(
            f'"{field}" {"INTEGER" if field in {"active", "manual"} else "TEXT"}'
            for field in STATE_FIELDS
        )
        conn.execute(
            "SELECT 1"
        )
        if snapshot is not None:
            values = [
                json.dumps(snapshot[field], ensure_ascii=False)
                if field in {"bosses", "participants", "claimed"}
                else snapshot[field]
                for field in STATE_FIELDS
            ]
            conn.execute(
                f"INSERT INTO world_event_state VALUES "
                f"({','.join('?' for _ in range(len(STATE_FIELDS) + 1))})",
                ("spirit_vein", *values),
            )
    migrations = build_migrations()
    migration = next(item for item in migrations if item.version == "world_events.006")
    assert migration in migrations_for_database(migrations, "player_db")
    assert migration not in migrations_for_database(migrations, "game_db")
    with DatabaseUnitOfWork(path) as uow:
        MigrationRunner((migration,)).apply(uow)


def read_state(path):
    with mysql_client.connect(path) as conn:
        row = conn.execute(
            "SELECT status,event_id,active,manual,started_at,ends_at,last_result "
            "FROM world_event_state WHERE user_id='spirit_vein'"
        ).fetchone()
    return row


def test_all_production_entries_use_lifecycle_operations():
    source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/world_events/presentation/world_events_commands.py'
    ).read_text(encoding="utf-8")
    assert "_save_state(state, SPIRIT_VEIN_EVENT_KEY)" not in source

    for start, end in (
        ("def _ensure_spirit_vein_state", "def _is_spirit_vein_active"),
        ("def _try_start_auto_spirit_vein", "def _start_spirit_vein_manual"),
        ("def _start_spirit_vein_manual", "def _close_spirit_vein_manual"),
        ("def _close_spirit_vein_manual", "def _ensure_daily_state"),
    ):
        section = source[source.index(start) : source.index(end, source.index(start))]
        assert "spirit_vein_lifecycle_application." in section

    assert "spirit_vein_lifecycle_application = SpiritVeinLifecycleApplication(" in source
    assert "SpiritVeinLifecycleService" not in source

    start_handler = source[
        source.index("async def start_spirit_vein_") : source.index(
            "@close_world_event.handle"
        )
    ]
    close_handler = source[
        source.index("async def close_spirit_vein_") : source.index(
            "@attack_demon_invasion.handle"
        )
    ]
    assert "spirit-vein:manual-start:{message_id}" in start_handler
    assert "_start_spirit_vein_manual(operation_id)" in start_handler
    assert "spirit-vein:manual-finish:{message_id}" in close_handler
    assert "_close_spirit_vein_manual(operation_id)" in close_handler
