import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import ActivityTaskClaimService
from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import apply_activity_task_claim
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.database import ReconcileService
from nonebot_plugin_xiuxian_2.features.activity_reward.task_claim_application import ActivityTaskClaimApplication
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


class ActivityTaskClaimTransactionTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.activity, self.game = root / "activity.db", root / "game.db"
        with db_backend.transaction(self.activity) as conn:
            conn.execute("INSERT INTO activity_task_progress VALUES('a','u','daily','d','t',2,2,0,'','')")
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',10)")
        with DatabaseUnitOfWork(self.game) as uow:
            apply_platform_schema(uow)
            apply_activity_task_claim(uow)
        self.service = ActivityTaskClaimService(self.activity, self.game)
        rewards = ({"type": "stone", "quantity": 50}, {"id": 101, "name": "任务令", "type": "道具", "quantity": 2})
        self.tasks = (("t", "daily", "d", 2, "灵石x50,任务令x2", rewards, "每日任务"),)

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
