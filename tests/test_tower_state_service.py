from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.tower.migrations import apply_tower_state
from nonebot_plugin_xiuxian_2.features.tower.state_application import TowerStateApplication
from nonebot_plugin_xiuxian_2.features.tower.state_repository import TOWER_FIELDS
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests.test_db_backend import db_backend


def _operations(database: Path):
    with db_backend.connection(database) as conn:
        return conn.execute(
            "SELECT operation_id,kind,period_key,snapshot "
            "FROM tower_state_operations ORDER BY operation_id"
        ).fetchall()


class FixedClock:
    def __init__(self, today: date) -> None:
        self._today = today

    def now(self):
        return datetime.combine(self._today, datetime.min.time(), tzinfo=timezone.utc)


def _migrate(database: Path) -> None:
    with DatabaseUnitOfWork(database) as uow:
        apply_tower_state(uow)


def _get(database: Path, today: date) -> dict:
    return TowerStateApplication(database, clock=FixedClock(today)).get("user")


def test_production_facade_has_no_per_field_write_bypass():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower'
    facade = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/tower_limit.py').read_text(encoding="utf-8")
    repository = (Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2/features/tower/state_repository.py").read_text(encoding="utf-8")

    assert "TowerStateApplication" in facade
    assert "TowerStateService" not in facade
    assert "update_or_write_data" not in facade
    assert "save_user_tower_info" not in facade
    assert "update_weekly_purchase" not in facade
    assert "DatabaseUnitOfWork" in repository
    assert "tower_state_operations" in repository


def test_tower_limit_uses_only_feature_owned_state_application():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower'
    source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/tower/tower_limit.py').read_text(encoding="utf-8")
    assert "PlayerDataManager" not in source
    assert "update_all_records" not in source
    assert "_state_application_instance = None" in source
    assert "def _state_application(" in source
    assert "TowerStateApplication(" in source
    assert "lock=_state_lock" in source
    assert "TowerStateService" not in source
