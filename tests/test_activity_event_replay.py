from __future__ import annotations

from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.core.errors import OperationConflictError
from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_event_receipts,
    apply_activity_state_schema,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity import service
from nonebot_plugin_xiuxian_2.features.activity import activity_pass


def _configure_activity(monkeypatch, database: Path, activities):
    with DatabaseUnitOfWork(database) as uow:
        apply_activity_state_schema(uow)
        apply_activity_event_receipts(uow)
    monkeypatch.setattr(service, "DB_PATH", database)
    monkeypatch.setattr(service, "ensure_activity_files", lambda: None)
    monkeypatch.setattr(service, "load_config", lambda: {"configured": True})
    monkeypatch.setattr(service, "get_gameplay_activities", lambda _config: activities)
    monkeypatch.setattr(service, "get_activity_tasks", lambda _config: [])
    monkeypatch.setattr(service, "_activity_pass_config", lambda _config: {"enabled": False})
    monkeypatch.setattr(
        service,
        "activity_runtime_state",
        lambda _config: {"ok": True, "can_produce": True, "features": {"points"}, "multiplier": 1},
    )
    monkeypatch.setattr(service, "activity_state", lambda _activity: (True, ""))
    monkeypatch.setattr(activity_pass, "_activity_pass_config", lambda _config: {"enabled": False})
    monkeypatch.setattr(activity_pass, "activity_runtime_state", lambda _config: {"ok": True, "features": set()})


