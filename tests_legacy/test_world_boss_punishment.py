from __future__ import annotations

import json
import importlib
from tests import mysql_client
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.boss.transaction_service import (
    WorldBossPunishmentService,
)


def test_boss_facade_defers_punishment_service_construction():
    world_boss = importlib.import_module(
        "nonebot_plugin_xiuxian_2.features.boss.presentation.boss_commands"
    )
    assert world_boss._world_boss_punishment_service_instance is None


BOSSES = [
    {"name": "甲", "jj": "感气境", "气血": 100},
    {"name": "乙", "jj": "练气境", "气血": 200},
    {"name": "丙", "jj": "筑基境", "气血": 300},
]


def create_service(tmp_path):
    database = tmp_path / "player.db"
    with mysql_client.connect(database) as conn:
        conn.execute(
            "SELECT 1"

        )
        conn.execute(
            "INSERT INTO world_boss_state VALUES('global',?,'old')",
            (json.dumps(BOSSES),),
        )
    return database, WorldBossPunishmentService(database)


def punish(
    service,
    *,
    operation_id="punish-1",
    action="single",
    expected_revision=0,
    expected_bosses=None,
    boss_number=2,
):
    return service.punish(
        operation_id=operation_id,
        action=action,
        expected_revision=expected_revision,
        expected_bosses=BOSSES if expected_bosses is None else expected_bosses,
        boss_number=boss_number,
    )


def read_session(database):
    with mysql_client.connect(database) as conn:
        row = conn.execute(
            "SELECT bosses,revision FROM world_boss_state WHERE state_key='global'"
        ).fetchone()
    return json.loads(row[0]), int(row[1])


def test_single_and_all_handlers_share_service_without_direct_save():
    source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/boss/presentation/boss_commands.py'
    ).read_text(encoding="utf-8")
    single = source[
        source.index("async def boss_delete_(") : source.index(
            "@boss_delete_all.handle"
        )
    ]
    delete_all = source[
        source.index("async def boss_delete_all_(") : source.index("@battle.handle")
    ]
    for section in (single, delete_all):
        assert "_punish_world_bosses(" in section
        assert "old_boss_info.save_boss(" not in section
        assert ".remove(" not in section
    assert '"single"' in single
    assert '"all"' in delete_all
    helper = source[
        source.index("def _punish_world_bosses(") : source.index("async def boss_delete_(")
    ]
    assert "boss_application.punishment_result(" in helper
    assert "boss_application.punishment_snapshot(" in helper
    assert "boss_application.punish(" in helper
    assert "_world_boss_punishment_service_instance = None" in source
    assert "def _world_boss_punishment_service(" in source
