from __future__ import annotations

import json
from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.features.world_events.application import (
    DemonWaveRefreshApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import (
    DatabaseUnitOfWork,
    MigrationRunner,
)
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


STATE_FIELDS = (
    "active", "status", "event_id", "event_type", "name", "period", "manual",
    "bosses", "participants", "claimed", "started_at", "ends_at", "last_result",
)
JSON_FIELDS = {"bosses", "participants", "claimed"}


def event_state():
    return {
        "active": 1,
        "status": "active",
        "event_id": "event-1",
        "event_type": "demon_invasion",
        "name": "魔修入侵",
        "period": "2026-07-14",
        "manual": 0,
        "bosses": {"练气境": {"wave": 1, "boss_hp": 0, "boss_max_hp": 1000}},
        "participants": {
            "p1": {
                "realm": "练气境",
                "wave": 1,
                "damage": 100,
                "reward_multiplier": 1.0,
            }
        },
        "claimed": {},
        "started_at": "2026-07-14 18:00:00",
        "ends_at": "2026-07-14 22:00:00",
        "last_result": "",
    }


def create_state_table(path, snapshot):
    with mysql_client.connect(path) as conn:
        definitions = ",".join(
            f'"{field}" {"INTEGER" if field in {"active", "manual"} else "TEXT"}'
            for field in STATE_FIELDS
        )
        conn.execute("SELECT 1")
        values = [
            json.dumps(snapshot[field], ensure_ascii=False)
            if field in JSON_FIELDS
            else snapshot[field]
            for field in STATE_FIELDS
        ]
        conn.execute(
            f"INSERT INTO world_event_state VALUES ({','.join('?' for _ in range(14))})",
            ("global", *values),
        )


def install_wave_migration(path):
    migrations = build_migrations()
    wave_migration = next(
        migration for migration in migrations if migration.version == "world_events.005"
    )
    assert wave_migration in migrations_for_database(migrations, "player_db")
    assert wave_migration not in migrations_for_database(migrations, "game_db")
    with DatabaseUnitOfWork(path) as uow:
        MigrationRunner((wave_migration,)).apply(uow)


