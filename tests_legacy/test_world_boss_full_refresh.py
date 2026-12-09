from __future__ import annotations

import json
import importlib
from tests import mysql_client
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.boss.transaction_service import (
    WorldBossFullRefreshService,
)


def test_boss_facade_defers_full_refresh_service_construction():
    world_boss = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.boss.presentation.boss_commands"
    )
    assert world_boss._world_boss_full_refresh_service_instance is None


OLD_BOSS = {
    "name": "旧首领",
    "jj": "练气境",
    "气血": 1000,
    "总血量": 1000,
    "真元": 100,
    "攻击": 100,
    "max_stone": 5000,
    "stone": 5000,
}
NEW_BOSSES = [
    {
        "name": "新首领",
        "jj": "感气境",
        "气血": 1100,
        "总血量": 1100,
        "真元": 110,
        "攻击": 110,
        "max_stone": 4000,
        "stone": 4000,
    },
    {
        "name": "新首领",
        "jj": "练气境",
        "气血": 2200,
        "总血量": 2200,
        "真元": 220,
        "攻击": 220,
        "max_stone": 6000,
        "stone": 6000,
    },
]
CONFIG = {
    "Boss名字": ["新首领"],
    "Boss灵石": {"感气境": [4000], "练气境": [6000]},
    "Boss倍率": {"气血": 300, "真元": 10, "攻击": 0.5},
}


def create_service(tmp_path):
    database = tmp_path / "player.db"
    with mysql_client.connect(database) as conn:
        conn.execute(
            "SELECT 1"

        )
        conn.execute(
            "INSERT INTO world_boss_state VALUES('global',?,'old')",
            (json.dumps([OLD_BOSS]),),
        )
    return database, WorldBossFullRefreshService(database, lambda: CONFIG)


def refresh(
    service,
    operation_id="refresh-1",
    trigger="manual",
    expected_revision=0,
    expected_bosses=None,
    expected_config=None,
    bosses=None,
):
    expected_bosses = [OLD_BOSS] if expected_bosses is None else expected_bosses
    bosses = NEW_BOSSES if bosses is None else bosses
    expected_config = expected_config or service.config_snapshot(
        CONFIG,
        [boss["jj"] for boss in bosses],
    )
    return service.refresh(
        operation_id=operation_id,
        trigger=trigger,
        expected_revision=expected_revision,
        expected_bosses=expected_bosses,
        expected_config=expected_config,
        bosses=bosses,
    )


def read_session(database):
    with mysql_client.connect(database) as conn:
        row = conn.execute(
            "SELECT bosses,revision FROM world_boss_state WHERE state_key='global'"
        ).fetchone()
    return json.loads(row[0]), int(row[1])


def test_scheduled_and_manual_entries_share_full_refresh_operation():
    source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    ).read_text(encoding="utf-8")
    helper = source[
        source.index("def _refresh_all_world_bosses") : source.index(
            "async def generate_all_bosses_task"
        )
    ]
    assert helper.index("_world_boss_full_refresh_service().get_result(") < helper.index(
        "create_all_bosses()"
    )
    assert "_world_boss_full_refresh_service().snapshot()" in helper
    assert "_world_boss_full_refresh_service().refresh(" in helper
    assert "_world_boss_full_refresh_service_instance = None" in source
    assert "def _world_boss_full_refresh_service(" in source
    assert "_sync_world_boss_cache(" in helper

    scheduled = source[
        source.index("async def generate_all_bosses_task") : source.index(
            "@register_legacy_shutdown"
        )
    ]
    manual = source[
        source.index("async def generate_all_bosses(") : source.index(
            "@create.handle"
        )
    ]
    for section in (scheduled, manual):
        assert "_refresh_all_world_bosses(" in section
        assert "create_all_bosses()" not in section
        assert "old_boss_info.save_boss(" not in section
    assert 'result.status == "duplicate"' in scheduled
    assert "world-boss-full-refresh:manual:{event_id}" in manual
