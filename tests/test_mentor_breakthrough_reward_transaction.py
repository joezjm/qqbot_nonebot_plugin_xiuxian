import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import MentorBreakthroughRewardService
from tests.test_db_backend import db_backend


class MentorBreakthroughRewardTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); root = Path(self.temp.name)
        self.game, self.player = root / "g.db", root / "p.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("DELETE FROM mentor_breakthrough_reward_operations")
            conn.executemany("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", [("m", 1000, 10), ("a", 500, 5)])
        with db_backend.transaction(self.player) as conn:
            conn.execute("DELETE FROM mentor_breakthrough_reward_operations")
            conn.executemany("INSERT INTO mentor VALUES (%s,%s,%s,%s,%s)", [
                ("m", None, '["a"]', "[]", 0), ("a", "m", "[]", "[]", 1),
            ])
        self.service = MentorBreakthroughRewardService(self.game, self.player)

    def tearDown(self): self.temp.cleanup()

    def call(self, operation="op", event="breakthrough:a:洞虚境:1", reward=100, expected=1000):
        return self.service.apply(operation, "m", "a", "洞虚境", event,
            expected_mentor_exp=expected, expected_apprentice_exp=500, expected_reward_count=1,
            reward_limit=3, reward_exp=reward, max_mentor_exp=2000, mentor_power=99,
            history_limit=50, mentor_desc="徒弟突破返修", apprentice_desc="突破回馈")


if __name__ == "__main__": unittest.main()
