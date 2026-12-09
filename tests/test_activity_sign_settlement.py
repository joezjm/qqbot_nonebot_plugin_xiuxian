import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivitySignSettlementService,
)
from tests.test_db_backend import db_backend


class ActivitySignSettlementTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.activity = root / "activity.db"
        self.game = root / "game.db"
        with db_backend.transaction(self.activity) as conn:
            conn.execute("INSERT INTO activity_user VALUES('u',2,'2026-07-13',5,'','')")
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES('u',10)")
        self.service = ActivitySignSettlementService(self.activity, self.game)
        self.daily = (
            {"type": "stone", "quantity": 50},
            {"id": 101, "name": "签到令", "type": "道具", "quantity": 2},
        )
        self.milestone = (
            {"type": "stone", "quantity": 30},
            {"id": 102, "name": "里程碑丹", "type": "丹药", "quantity": 1},
        )

    def tearDown(self):
        self.tmp.cleanup()

    def settle(self, operation_id="op", *, service=None, **changes):
        args = {
            "operation_id": operation_id,
            "user_id": "u",
            "sign_date": "2026-07-14",
            "expected_sign_days": 2,
            "expected_total_sign_days": 5,
            "daily_rewards": self.daily,
            "milestone_rewards": self.milestone,
            "max_goods_num": 100,
            "daily_reward_text": "灵石x50,签到令x2",
            "milestone_reward_text": "灵石x30,里程碑丹x1",
        }
        args.update(changes)
        return (service or self.service).settle(**args)


if __name__ == "__main__":
    unittest.main()
