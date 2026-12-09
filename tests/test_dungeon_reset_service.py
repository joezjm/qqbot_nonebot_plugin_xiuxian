from __future__ import annotations

from tests import mysql_client
from concurrent.futures import ThreadPoolExecutor
from threading import RLock
from types import SimpleNamespace

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import (
    DungeonResetResult,
    DungeonResetService,
)
from nonebot_plugin_xiuxian_2.compatibility.legacy_dungeon_reset import (
    DungeonResetResult as LegacyDungeonResetResult,
    DungeonResetService as LegacyDungeonResetService,
)
from nonebot_plugin_xiuxian_2.features.dungeon.presentation.dungeon_manager import (
    DungeonManager,
    DungeonTemplate,
)


def create_database(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    database = tmp_path / "player.db"
    with mysql_client.connect(database) as conn:
        conn.execute(
            "SELECT 1"

        )
        conn.execute(
            "INSERT INTO dungeon_global_state VALUES('0','old','Old','2026-07-13')"
        )
        conn.execute(
            "SELECT 1"


        )
        conn.executemany(
            "INSERT INTO player_dungeon_status VALUES(?,?,?,?,?,?,?)",
            (
                ("u1", "old", "Old", "exploring", 3, 4, "2026-07-13"),
                ("u2", "old", "Old", "completed", 4, 4, "2026-07-13"),
            ),
        )
    return database


def test_reset_service_and_result_keep_legacy_import_identity():
    assert DungeonResetService is LegacyDungeonResetService
    assert DungeonResetResult is LegacyDungeonResetResult


def dungeon(number=1):
    return {
        "dungeon_id": f"d{number}",
        "dungeon_name": f"Dungeon {number}",
        "total_layers": number + 4,
        "dungeon_type": "explore",
        "description": f"snapshot {number}",
    }


def full_dungeon():
    return {
        "dungeon_id": "published",
        "dungeon_name": "Published Dungeon",
        "total_layers": 7,
        "dungeon_type": "challenge",
        "description": "durable snapshot",
        "events": [
            {
                "event_id": "monster",
                "weight": 3,
                "description": "Published monster",
                "battle": {"monster_templates": ["elite"]},
            },
            {
                "event_id": "spirit_stone",
                "weight": 1,
                "reward": {"spirit_stone": [11, 22]},
            },
        ],
        "monster_templates": {
            "elite": {
                "name_prefix": ["Ancient"],
                "base_names": ["Guard"],
                "hp_range": [2, 3],
                "reward": {"stone": [5, 9]},
            }
        },
        "boss": {
            "name": "Snapshot Boss",
            "hp_range": [8, 9],
            "skills": [14501],
            "reward": {"stone": [90, 100]},
        },
    }


def state(database):
    with mysql_client.connect(database) as conn:
        global_state = conn.execute(
            "SELECT user_id,dungeon_id,dungeon_name,date "
            "FROM dungeon_global_state WHERE user_id='0'"
        ).fetchone()
        players = conn.execute(
            "SELECT user_id,dungeon_id,dungeon_name,dungeon_status,current_layer,"
            "total_layers,last_reset_date FROM player_dungeon_status ORDER BY user_id"
        ).fetchall()
        operations = conn.execute(
            "SELECT operation_id,business_date,generation,source,dungeon_snapshot,"
            "result_json,status FROM dungeon_reset_operations ORDER BY generation"
        ).fetchall() if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='dungeon_reset_operations'"
        ).fetchone() else []
    return global_state, players, operations


def published_global_state(database):
    columns = (
        "dungeon_id",
        "dungeon_name",
        "date",
        "total_layers",
        "dungeon_type",
        "description",
        "reset_generation",
        "reset_operation_id",
    )
    with mysql_client.connect(database) as conn:
        row = conn.execute(
            "SELECT " + ",".join(columns)
            + " FROM dungeon_global_state WHERE user_id='0'"
        ).fetchone()
    return dict(zip(columns, row))


def test_manager_legacy_snapshot_uses_config_for_missing_runtime_fields():
    complete = full_dungeon()
    template_data = {
        "id": complete["dungeon_id"],
        "name": complete["dungeon_name"],
        "total_layers": complete["total_layers"],
        "type": complete["dungeon_type"],
        "description": complete["description"],
        "events": complete["events"],
        "monster_templates": complete["monster_templates"],
        "boss": complete["boss"],
    }
    legacy_snapshot = {
        "dungeon_id": complete["dungeon_id"],
        "dungeon_name": complete["dungeon_name"],
        "total_layers": complete["total_layers"],
        "dungeon_type": complete["dungeon_type"],
        "description": complete["description"],
    }
    manager = object.__new__(DungeonManager)
    manager.dungeon_templates = [DungeonTemplate(template_data)]
    manager.reset_service = SimpleNamespace(
        operation_result=lambda operation_id: DungeonResetResult(
            status="duplicate",
            operation_id=operation_id,
            business_date="2026-07-14",
            generation=1,
            source="daily",
            dungeon_snapshot=legacy_snapshot,
            operation_status="completed",
        )
    )

    restored = manager._published_template(
        {
            "dungeon_id": complete["dungeon_id"],
            "reset_operation_id": "legacy-operation",
            "dungeon_name": None,
            "total_layers": None,
            "dungeon_type": None,
            "description": None,
        }
    )

    assert manager._template_snapshot(restored) == complete
    assert restored.name != "None"
    assert restored.type != "None"
    assert restored.description != "None"


def test_manager_none_global_fields_do_not_replace_durable_snapshot():
    complete = full_dungeon()
    manager = object.__new__(DungeonManager)
    manager.dungeon_templates = []
    manager.reset_service = SimpleNamespace(
        operation_result=lambda operation_id: DungeonResetResult(
            status="duplicate",
            operation_id=operation_id,
            business_date="2026-07-14",
            generation=1,
            source="daily",
            dungeon_snapshot=complete,
            operation_status="completed",
        )
    )

    restored = manager._published_template(
        {
            "dungeon_id": complete["dungeon_id"],
            "reset_operation_id": "published-operation",
            "dungeon_name": None,
            "total_layers": None,
            "dungeon_type": None,
            "description": None,
        }
    )

    assert manager._template_snapshot(restored) == complete


def test_manager_replaying_old_reset_keeps_current_publication_in_memory():
    old = SimpleNamespace(
        id="old", name="Old", total_layers=5, type="explore", description="old"
    )
    current = SimpleNamespace(
        id="current",
        name="Current",
        total_layers=6,
        type="explore",
        description="current",
    )
    manager = object.__new__(DungeonManager)
    manager.dungeon_templates = [old, current]
    manager.current_dungeon = current
    manager._get_current_date = lambda: "2026-07-14"
    manager._get_global_state = lambda: {"dungeon_id": "current"}
    manager.reset_service = SimpleNamespace(
        reset=lambda *args, **kwargs: DungeonResetResult(
            status="duplicate",
            operation_id="old-operation",
            business_date="2026-07-14",
            generation=1,
            source="manual",
            dungeon_snapshot={
                "dungeon_id": "old",
                "dungeon_name": "Old",
                "total_layers": 5,
            },
            operation_status="completed",
        )
    )

    result = manager.reset_dungeon("old-operation", source="manual")

    assert result.dungeon_snapshot["dungeon_id"] == "old"
    assert manager.current_dungeon is current
