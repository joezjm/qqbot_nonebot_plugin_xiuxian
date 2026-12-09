"""Detail-view action summary: same claim sources as the center card.

The detail view (``activity_info_text``) must surface the same action tips as
the center card for the same player, covering every source the one-click claim
covers. Written as ``unittest.TestCase`` because the CI quality job collects
tests with ``python -m unittest discover``.
"""

from __future__ import annotations

from datetime import datetime
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.center import (
    claimable_reward_count,
)
from nonebot_plugin_xiuxian_2.features.activity.read_model_application import (
    ActivityReadModelApplication,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.migrations import (
    apply_activity_state_schema,
)


NOW = datetime(2026, 10, 15, 12)
ACTIVITY_KEY = "spring"

STAGE = {
    "key": "closed",
    "name": "攻坚期",
    "start_time": "2026-09-01",
    "end_time": "2026-10-01",
    "features": ["sign"],
    "rewards": [{"key": "stage", "name": "阶段礼", "reward": "灵石x100"}],
}

RANK_CONFIG = {
    "boards": [{"key": "points", "label": "积分榜", "source": "points", "limit": 10}],
    "rewards": [
        {
            "board": "points",
            "rank_min": 1,
            "rank_max": 1,
            "key": "champion",
            "name": "榜首",
            "reward": "灵石x1000",
        }
    ],
}

BOSS = {
    "key": "boss",
    "type": "activity_boss",
    "enabled": True,
    "name": "活动首领",
    "start_time": "0",
    "end_time": "无限",
    "server_milestones": [
        {"key": "m1", "hp_percent": 30, "name": "进度一", "reward": "灵石x10"}
    ],
    "rank_rewards": [
        {"rank_min": 1, "rank_max": 3, "name": "前三", "reward": "灵石x20"}
    ],
}

COLLECT = {
    "key": "collect",
    "type": "collect_words",
    "enabled": True,
    "name": "集字活动",
    "start_time": "0",
    "end_time": "无限",
    "pity_threshold": 5,
    "drop_events": ["sign"],
}

PASS_CONFIG = {
    "enabled": True,
    "level_exp": 100,
    "max_level": 12,
    "level_rewards": [{"level": 1, "name": "一阶", "reward": "灵石x10"}],
}


def _config(**overrides) -> dict:
    extensions = {
        "activity_pass": {"enabled": False},
        "activity_info_mode": "full",
    }
    extensions.update(overrides.pop("extensions", {}))
    config = {
        "template_key": ACTIVITY_KEY,
        "enabled": True,
        "name": "春日庆典",
        "start_time": "0",
        "end_time": "无限",
        "daily_tasks": [],
        "weekly_tasks": [],
        "extensions": extensions,
    }
    config.update(overrides)
    return config


class ActivityDetailActionTipsTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.database = Path(tmp.name) / "game.db"
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            apply_activity_state_schema(uow)

    def _application(self, config: dict) -> ActivityReadModelApplication:
        return ActivityReadModelApplication(
            self.database,
            config_loader=lambda: config,
            clock=SimpleNamespace(now=lambda: NOW),
        )

    @staticmethod
    def _seed(uow: DatabaseUnitOfWork, rows: list[tuple[str, tuple]]) -> None:
        for sql, params in rows:
            uow.execute(sql, params)


if __name__ == "__main__":
    unittest.main()
