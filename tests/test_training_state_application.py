from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from nonebot_plugin_xiuxian_2.features.training.migrations import apply_training_state
from nonebot_plugin_xiuxian_2.features.training.state_application import TrainingStateApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork


class FixedClock:
    def __init__(self, now=datetime(2026, 7, 14, 20, 0, tzinfo=timezone.utc)):
        self._now = now

    def now(self):
        return self._now


def test_training_limit_defaults_to_feature_state_application():
    root = (Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training'
    source = ((Path(__file__).parents[1]) / 'nonebot_plugin_xiuxian_2/features/training/training_limit.py').read_text(encoding="utf-8")

    assert "TrainingStateApplication" in source
    assert "TrainingStateService" not in source
    assert "state_application.get(user_id)" in source


