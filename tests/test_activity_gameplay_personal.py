import asyncio
from datetime import datetime, timezone
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.application import ActivityApplication
from nonebot_plugin_xiuxian_2.features.activity.migrations import apply_activity_state_schema
from nonebot_plugin_xiuxian_2.features.activity.read_model_application import ActivityReadModelApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.presentation import activity_commands as activity_module
from nonebot_plugin_xiuxian_2.features.activity.presentation.activity_config import load_config
from nonebot_plugin_xiuxian_2.features.activity.activity_rules import get_gameplay_activities


class TestActivityGameplayPersonal(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        self.config = load_config()
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_state_schema(uow)
            uow.execute("INSERT INTO activity_user(user_id, sign_days, total_sign_days, last_sign_date) VALUES('user-1', 4, 9, '2026-10-05')")
        self.activities = {a["type"]: a for a in get_gameplay_activities(self.config)}
        self.collect = self.activities["collect_words"]
        self.points = self.activities["event_points"]
        self.boss = self.activities["activity_boss"]

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _application(self) -> ActivityReadModelApplication:
        return ActivityReadModelApplication(
            self.database, config_loader=lambda: self.config
        )


if __name__ == "__main__":
    unittest.main()
