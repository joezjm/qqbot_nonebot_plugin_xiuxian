from __future__ import annotations

import json
from tests import mysql_client
from pathlib import Path
from unittest.mock import patch

import pytest

from nonebot_plugin_xiuxian_2.features.training.event_repository import TrainingEventSqlRepository
from nonebot_plugin_xiuxian_2.features.training.migrations import (
    apply_training_event_operations,
    apply_training_event_player,
    apply_training_event_resolutions,
)
from nonebot_plugin_xiuxian_2.features.training.application import TrainingApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database


def _databases(tmp_path: Path) -> tuple[Path, Path]:
    game = tmp_path / "game.db"
    player = tmp_path / "player.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute(
            "SELECT 1"

        )
        uow.execute(
            "SELECT 1"


        )
        uow.execute("INSERT INTO user_xiuxian VALUES ('u','道友','筑基初期',100,200,50,3)")
        uow.execute(
            "CREATE TABLE BuffInfo(user_id TEXT PRIMARY KEY,sub_buff INTEGER DEFAULT 0,"
            "faqi_buff INTEGER DEFAULT 0,armor_buff INTEGER DEFAULT 0)"
        )
        apply_training_event_operations(uow)
        apply_training_event_resolutions(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_training_event_player(uow)
        uow.execute(
            "INSERT INTO training(user_id,progress,last_time,points,completed,max_progress,last_event,weekly_purchases) "
            "VALUES ('u',1,'2026-01-01',2,0,1,'old','{}')"
        )
    return game, player


def _request(repo: TrainingEventSqlRepository, operation_id: str = "op") -> dict:
    return {
        "operation_id": operation_id,
        "user_id": "u",
        "expected_state": {
            "progress": 1,
            "last_time": "2026-01-01",
            "points": 2,
            "completed": 0,
            "max_progress": 1,
            "last_event": "old",
            "weekly_purchases": {},
        },
        "state": {
            "progress": 2,
            "last_time": "2026-01-02",
            "points": 2,
            "completed": 0,
            "max_progress": 2,
            "last_event": "new",
            "weekly_purchases": {},
        },
        "expected_user": {"stone": 100, "exp": 200, "hp": 50, "mp": 3},
        "stone_delta": 10,
        "items": ({"id": 7, "name": "草药", "type": "药材", "amount": 1},),
        "max_goods_num": 99,
    }


def test_training_migrations_are_routed_to_their_own_databases() -> None:
    migrations = build_migrations()
    assert [item.version for item in migrations_for_database(migrations, "game_db") if item.version.startswith("training.")] == ["training.001", "training.003", "training.004", "training.005"]
    assert [item.version for item in migrations_for_database(migrations, "player_db") if item.version.startswith("training.")] == ["training.002", "training.006", "training.007"]
