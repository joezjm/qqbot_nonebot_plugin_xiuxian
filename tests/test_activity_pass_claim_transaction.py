import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import apply_activity_pass_claim
from nonebot_plugin_xiuxian_2.features.activity_reward.pass_claim_application import ActivityPassClaimApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, ReconcileService
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from nonebot_plugin_xiuxian_2.features.activity.transaction_service import ActivityPassClaimService
from tests.test_db_backend import db_backend


class ActivityPassClaimTransactionTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.activity = root / "activity.db"
        self.game = root / "game.db"
        with db_backend.transaction(self.activity) as conn:
            conn.execute("INSERT INTO activity_pass_balance VALUES('festival','u',20,220,2,'')")
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',10)")
        with DatabaseUnitOfWork(self.game) as uow:
            apply_platform_schema(uow)
            apply_activity_pass_claim(uow)
        self.application = ActivityPassClaimApplication(self.game, self.activity)
        self.service = ActivityPassClaimService(self.activity, self.game)
        self.rewards = (
            {
                "level": 1,
                "name": "初入庆典",
                "reward": "灵石x50",
                "reward_items": ({"type": "stone", "quantity": 50},),
            },
            {
                "level": 2,
                "name": "勤修补给",
                "reward": "战令牌x2",
                "reward_items": (
                    {"id": 101, "name": "战令牌", "type": "道具", "quantity": 2},
                ),
            },
        )

    def tearDown(self):
        self.tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
