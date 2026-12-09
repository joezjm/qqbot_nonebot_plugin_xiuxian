from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import nonebot
import pytest

nonebot.init()

from nonebot_plugin_xiuxian_2.features.training.transaction_service import (
    TRAINING_FIELDS,
    TrainingStateService,
)
from tests.test_db_backend import db_backend


def _operation_rows(database: Path):
    with db_backend.connection(database) as conn:
        return conn.execute(
            "SELECT operation_id,kind,period_key,snapshot "
            "FROM training_state_operations ORDER BY operation_id"
        ).fetchall()


def test_production_facade_has_no_per_field_write_bypass():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training'
    facade = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training/training_limit.py').read_text(encoding="utf-8")
    repository = (Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2/features/training/state_repository.py").read_text(encoding="utf-8")

    assert "TrainingStateApplication" in facade
    assert "TrainingStateService" not in facade
    assert "update_or_write_data" not in facade
    assert "save_user_training_info" not in facade
    assert "update_weekly_purchase" not in facade
    assert "DatabaseUnitOfWork" in repository
    assert "training_state_operations" in repository


def test_training_limit_uses_feature_state_application_without_legacy_manager():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training'
    source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training/training_limit.py').read_text(encoding="utf-8")
    assert "_state_application_instance = None" in source
    assert "def _state_application(" in source
    assert "TrainingStateApplication(" in source
    assert "PlayerDataManager" not in source
    assert "lock=_player_data_manager().lock" not in source
    assert "TrainingStateService" not in source
    assert "player_data_manager = PlayerDataManager()" not in source
