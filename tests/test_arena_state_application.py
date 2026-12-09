from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.features.arena.migrations import apply_arena_state
from nonebot_plugin_xiuxian_2.features.arena.state_application import ArenaStateApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class FixedClock:
    def __init__(self, now=datetime(2026, 7, 14, 20, 0, tzinfo=timezone.utc)):
        self._now = now

    def now(self):
        return self._now


class TrackingLock:
    def __init__(self) -> None:
        self.entered = 0

    def __enter__(self):
        self.entered += 1
        return self

    def __exit__(self, _type, _value, _traceback):
        return False


def test_arena_limit_defaults_to_feature_state_application():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena'
    source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/arena_limit.py').read_text(encoding="utf-8")

    assert "ArenaStateApplication" in source
    assert "ArenaStateService" not in source
    assert "state_application.get(user_id)" in source


def test_arena_limit_ranking_defaults_to_feature_state_application():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena'
    source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/arena/arena_limit.py').read_text(encoding="utf-8")

    assert "state_application.ranking(limit)" in source
    assert "get_all_field_data(self.table_name, \"score\")" not in source


