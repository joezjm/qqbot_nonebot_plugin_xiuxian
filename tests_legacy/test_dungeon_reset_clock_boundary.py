from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from importlib import import_module
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon.application import DungeonApplication
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_explore_player_schema
from nonebot_plugin_xiuxian_2.features.dungeon.reset_repository import DungeonResetSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.presentation import dungeon_commands as dungeon
from nonebot_plugin_xiuxian_2.features.dungeon.presentation.dungeon_manager import DungeonManager, DungeonTemplate

manager_module = import_module("nonebot_plugin_xiuxian_2.features.dungeon.presentation.dungeon_manager")


class Clock:
    def __init__(self, *values):
        self.values = iter(values)
        self.value = values[0]
        self.calls = 0

    def now(self):
        self.calls += 1
        self.value = next(self.values, self.value)
        return self.value


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "player.db"
    with DatabaseUnitOfWork(path) as uow:
        apply_dungeon_explore_player_schema(uow)
    return path


def manager(database, clock):
    instance = object.__new__(DungeonManager)
    instance._lock = RLock()
    instance.clock = clock
    instance.business_timezone = ZoneInfo("Asia/Shanghai")
    instance.ids = SimpleNamespace(new_id=lambda: "generated")
    template = DungeonTemplate({"id": "d1", "name": "Trial", "total_layers": 3})
    instance.random = SimpleNamespace(choice=Mock(return_value=template))
    instance.dungeon_templates = [template]
    instance.current_dungeon = None
    instance.dungeon_application = DungeonApplication(database.parent / "missing-game.db", database, clock=clock)
    return instance


@pytest.mark.parametrize(
    ("instant", "zone", "expected"),
    [
        ("2026-07-13T15:59:59+00:00", "Asia/Shanghai", "2026-07-13"),
        ("2026-07-13T16:01:00+00:00", "Asia/Shanghai", "2026-07-14"),
        ("2026-07-14T00:01:00+00:00", "America/Los_Angeles", "2026-07-13"),
        ("2026-11-01T05:30:00+00:00", "America/New_York", "2026-11-01"),
        ("2026-11-01T06:30:00+00:00", "America/New_York", "2026-11-01"),
    ],
)
def test_manager_business_date_uses_injected_timezone(instant, zone, expected):
    instance = object.__new__(DungeonManager)
    instance.clock = Clock(datetime.fromisoformat(instant))
    instance.business_timezone = ZoneInfo(zone)
    assert instance._get_current_date() == expected


def test_runtime_lazy_manager_injects_clock_and_scheduler_timezone(monkeypatch):
    clock = Clock(datetime(2026, 7, 13, 16, 1, tzinfo=timezone.utc))
    zone = ZoneInfo("Asia/Shanghai")
    constructor = Mock()
    monkeypatch.setattr(dungeon, "_dungeon_manager_instance", None)
    monkeypatch.setattr(dungeon, "runtime_clock", clock)
    monkeypatch.setattr(dungeon, "scheduler", SimpleNamespace(timezone=zone))
    monkeypatch.setattr(dungeon, "DungeonManager", constructor)
    assert dungeon._dungeon_manager() is constructor.return_value
    assert dungeon._dungeon_manager() is constructor.return_value
    constructor.assert_called_once_with(clock=clock, business_timezone=zone)


def test_manager_constructor_forwards_clock_to_application(tmp_path, monkeypatch):
    clock = Clock(datetime(2026, 7, 13, 16, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(DungeonManager, "_has_init", False)
    monkeypatch.setattr(DungeonManager, "_load_dungeon_templates", lambda self: [])
    monkeypatch.setattr(DungeonManager, "_load_or_init_today_dungeon", lambda self: None)
    monkeypatch.setattr(manager_module, "get_paths", lambda: SimpleNamespace(
        data=tmp_path, game_db=tmp_path / "game.db", player_db=tmp_path / "player.db",
    ))
    instance = object.__new__(DungeonManager)
    DungeonManager.__init__(instance, clock=clock, business_timezone=ZoneInfo("Asia/Shanghai"))
    assert instance.dungeon_application.clock is clock
    assert instance.dungeon_application.ledger.clock is clock
    assert not (tmp_path / "player.db").exists()


@pytest.mark.parametrize("state", [None, {"date": "2026-07-13"}])
def test_unpublished_progress_never_invents_today(state):
    instance = object.__new__(DungeonManager)
    instance._lock = RLock()
    instance.current_dungeon = None
    instance.sync_current_dungeon = lambda: None
    instance._get_global_state = lambda: state
    instance.clock = SimpleNamespace(now=Mock(side_effect=AssertionError("no synthetic date")))
    progress = instance.get_dungeon_progress()
    assert progress["total_layers"] == 0
    assert "dungeon_id" not in progress
    assert progress["date"] == (state or {}).get("date", "")
    instance.clock.now.assert_not_called()


def test_automatic_operation_id_requires_explicit_business_date():
    with pytest.raises(TypeError):
        DungeonResetSqlRepository.automatic_operation_id()
    with pytest.raises(ValueError):
        DungeonResetSqlRepository.automatic_operation_id(None)
