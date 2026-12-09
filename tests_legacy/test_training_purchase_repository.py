from __future__ import annotations

import json
from tests import mysql_client
from datetime import datetime, timezone
from pathlib import Path

import pytest

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

from nonebot_plugin_xiuxian_2.features.training.application import TrainingApplication
from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_event_player, apply_training_purchase_operations
from nonebot_plugin_xiuxian_2.features.training.purchase_repository import TrainingPurchaseSqlRepository


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 9, 27, 12, 34, 56, tzinfo=timezone.utc)


def _databases(tmp_path: Path) -> tuple[Path, Path]:
    game, player = tmp_path / "game.db", tmp_path / "player.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute(
            "SELECT 1"
        )
        uow.execute(
            "SELECT 1"


        )
        uow.execute("INSERT INTO user_xiuxian(user_id) VALUES ('u')")
        apply_training_purchase_operations(uow)
    with DatabaseUnitOfWork(player) as uow:
        apply_training_event_player(uow)
        uow.execute(
            "INSERT INTO training(user_id,points,weekly_purchases) VALUES (?,?,?)",
            ("u", 100, json.dumps({"_last_reset": "2026-09-27", "7": 1})),
        )
    return game, player


def _request(**overrides: object) -> dict[str, object]:
    request: dict[str, object] = {
        "item_id": 7,
        "item_name": "草药",
        "item_type": "药材",
        "quantity": 2,
        "unit_cost": 10,
        "weekly_limit": 5,
        "expected_points": 100,
        "expected_weekly_purchases": {"_last_reset": "2026-09-27", "7": 1},
        "max_goods_num": 99,
        "bind_flag": 1,
        "today": "2026-09-27",
    }
    request.update(overrides)
    return request


def _repo(tmp_path: Path) -> tuple[TrainingPurchaseSqlRepository, Path, Path]:
    game, player = _databases(tmp_path)
    return TrainingPurchaseSqlRepository(game, player, clock=FixedClock()), game, player


@pytest.mark.parametrize(
    ("overrides", "status"),
    [
        ({"unit_cost": 60}, "points_insufficient"),
        ({"quantity": 5}, "limit_reached"),
        ({"max_goods_num": 1}, "inventory_full"),
        ({"expected_points": 99}, "state_changed"),
    ],
)
def test_purchase_rejections_leave_both_databases_unchanged(
    tmp_path: Path, overrides: dict[str, object], status: str
) -> None:
    repo, game, player = _repo(tmp_path)
    result = repo.purchase("reject", "u", **_request(**overrides))
    assert result.status == status
    with mysql_client.connect(game) as connection:
        assert connection.execute("SELECT COUNT(*) FROM back").fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM training_purchase_operations"
        ).fetchone()[0] == 0
    with mysql_client.connect(player) as connection:
        assert connection.execute("SELECT points FROM training").fetchone()[0] == 100


def test_purchase_migration_backfills_legacy_operation_columns(tmp_path: Path) -> None:
    game = tmp_path / "game.db"
    with DatabaseUnitOfWork(game) as uow:
        uow.execute("SELECT 1")
        apply_training_purchase_operations(uow)
        columns = {
            str(row["name"])
            for row in uow.query_all("PRAGMA table_info(training_purchase_operations)")
        }
    assert {"operation_id", "payload", "quantity", "cost", "points", "purchased", "inventory"}.issubset(columns)
