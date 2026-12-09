from __future__ import annotations

import json
from tests import mysql_client
from datetime import datetime, timezone
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_event_player, apply_training_reset_operations
from nonebot_plugin_xiuxian_2.features.training.reset_repository import TrainingResetSqlRepository


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 27, 12, 34, 56, tzinfo=timezone.utc)


def _databases(tmp_path: Path) -> tuple[Path, Path]:
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1")
        uow.executemany(
            "INSERT INTO user_xiuxian VALUES (?)", (("u1",), ("u2",), ("u3",))
        )
        apply_training_reset_operations(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_training_event_player(uow)
        uow.executemany(
            "INSERT INTO training(user_id,progress,last_time,points,completed,max_progress,last_event,weekly_purchases) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                ("u1", 8, "2026-09-26 01:00:00", 91, 4, 12, "旧事件", '{"1":2}'),
                ("u2", 0, None, 0, 0, 0, "", '{"_last_reset":"2026-09-27"}'),
            ),
        )
    return game, player


def _repo(tmp_path: Path) -> tuple[TrainingResetSqlRepository, Path, Path]:
    game, player = _databases(tmp_path)
    return TrainingResetSqlRepository(game, player, clock=FixedClock()), game, player


