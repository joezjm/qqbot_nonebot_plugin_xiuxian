from __future__ import annotations

import json
from tests import mysql_client
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.training.transaction_service import (
    TrainingResetService,
)


STATE_COLUMNS = (
    "progress,last_time,points,completed,max_progress,last_event,weekly_purchases"
)


def create_databases(tmp_path):
    game_database = tmp_path / "game.db"
    player_database = tmp_path / "player.db"
    with mysql_client.connect(game_database) as conn:
        conn.executescript(
            "DROP TABLE user_xiuxian;"


        )
    with mysql_client.connect(player_database) as conn:
        conn.execute(
            "DROP TABLE user_xiuxian;"


        )
        conn.executemany(
            "INSERT INTO training VALUES(?,?,?,?,?,?,?,?)",
            (
                (
                    "u1",
                    8,
                    "2026-07-14 07:30:00",
                    91,
                    4,
                    12,
                    "旧事件",
                    json.dumps({"1": 2, "_last_reset": "2026-07-07"}),
                ),
                (
                    "u2",
                    0,
                    None,
                    0,
                    0,
                    0,
                    "",
                    json.dumps({"_last_reset": "2026-07-14"}),
                ),
            ),
        )
    return game_database, player_database


def get_training(database, user_id):
    with mysql_client.connect(database) as conn:
        return conn.execute(
            f"SELECT {STATE_COLUMNS} FROM training WHERE user_id=?",
            (user_id,),
        ).fetchone()


def test_production_entry_uses_resumable_reset_service():
    root = Path(__file__).parents[1]
    source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/admin/presentation/admin_commands.py'
    ).read_text(encoding="utf-8")
    handler = source.split("async def training_reset_", 1)[1].split(
        "@tower_reset.handle", 1
    )[0]
    assert "training_reset_limits(operation_id, operator_id)" in handler
    assert "await spawn_admin_job(" in handler
    assert "training_limit.reset_limits(" not in handler
    limit_source = (
        (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training/training_limit.py'
    ).read_text(encoding="utf-8")
    assert 'update_all_records("training", "last_time"' not in limit_source
