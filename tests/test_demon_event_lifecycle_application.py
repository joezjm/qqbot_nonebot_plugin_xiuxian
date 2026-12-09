import json
from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.features.world_events.application import DemonEventLifecycleApplication
from nonebot_plugin_xiuxian_2.features.world_events.event_state import read_event_state
from nonebot_plugin_xiuxian_2.features.world_events.migrations import (
    apply_world_events_lifecycle,
    apply_world_events_player,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


STATE_FIELDS = (
    "active", "status", "event_id", "event_type", "name", "period", "manual",
    "bosses", "participants", "claimed", "started_at", "ends_at", "last_result",
)
JSON_FIELDS = {"bosses", "participants", "claimed"}


def idle_state():
    state = {
        field: {} if field in JSON_FIELDS else 0 if field in {"active", "manual"} else ""
        for field in STATE_FIELDS
    }
    state["status"] = "idle"
    return state


def active_state(event_id="event-1", manual=0):
    state = idle_state()
    state.update({
        "active": 1,
        "status": "active",
        "event_id": event_id,
        "event_type": "demon_invasion",
        "name": "魔修入侵",
        "period": "2026-07-14",
        "manual": manual,
        "bosses": {"练气境": {"wave": 1}},
        "started_at": "18:00",
        "ends_at": "22:00",
    })
    return state


def apply_schema(path, state=None):
    with DatabaseUnitOfWork(path, immediate=True) as uow:
        apply_world_events_player(uow)
        apply_world_events_lifecycle(uow)
        if state is not None:
            columns = ",".join(f'"{field}"' for field in STATE_FIELDS)
            values = [
                json.dumps(state[field], ensure_ascii=False) if field in JSON_FIELDS else state[field]
                for field in STATE_FIELDS
            ]
            uow.execute(
                f"INSERT INTO world_event_state(user_id,{columns}) VALUES(?,{','.join('?' for _ in STATE_FIELDS)})",
                ("global", *values),
            )


