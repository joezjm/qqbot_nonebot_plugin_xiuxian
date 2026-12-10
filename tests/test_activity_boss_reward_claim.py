from uuid import uuid4
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity.transaction_service import BossRewardClaimService
from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import (
    apply_activity_boss_milestone_claim,
    apply_activity_boss_rank_claim,
)
from nonebot_plugin_xiuxian_2.features.activity_reward.boss_milestone_claim_application import ActivityBossMilestoneClaimApplication
from nonebot_plugin_xiuxian_2.features.activity_reward.boss_rank_claim_application import ActivityBossRankClaimApplication
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, ReconcileService
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema
from tests.test_db_backend import db_backend


def _unique(prefix: str) -> str:
    """An operation id or user of this run only: receipt tables keep earlier rows."""
    return f"{prefix}-{uuid4().hex[:12]}"

class ActivityBossRewardClaimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); root = Path(self.tmp.name)
        (root / "activity").mkdir()
        self.activity, self.game = root / "activity" / "activity.db", root / "game.db"
        with db_backend.transaction(self.activity) as conn:
            conn.execute("INSERT INTO activity_boss_milestone(activity_key,milestone_key,unlocked_time) VALUES('a','m1','')")
            conn.execute("INSERT INTO activity_boss_damage(activity_key,user_id,total_damage,update_time) VALUES('a','u',100,'')")
            conn.execute("INSERT INTO activity_boss_damage(activity_key,user_id,total_damage,update_time) VALUES('a','v',50,'')")
        with db_backend.transaction(self.game) as conn:
            conn.execute("INSERT INTO user_xiuxian(user_id,stone) VALUES('u',0)")
        with DatabaseUnitOfWork(self.game) as uow:
            apply_platform_schema(uow)
            apply_activity_boss_milestone_claim(uow)
            apply_activity_boss_rank_claim(uow)
        self.application = ActivityBossMilestoneClaimApplication(self.game, self.activity)
        self.rank_application = ActivityBossRankClaimApplication(self.game, self.activity)
        self.service = BossRewardClaimService(self.activity, self.game, max_goods_num=100)

    def tearDown(self): self.tmp.cleanup()

    def test_composite_claim_uses_stable_child_operation_ids(self):
        from nonebot_plugin_xiuxian_2.features.activity import activity_boss

        with (
            patch.object(activity_boss, "claim_boss_milestone_reward", return_value=(True, "进度奖励")) as milestone,
            patch.object(activity_boss, "claim_boss_rank_reward", return_value=(True, "排行奖励")) as rank,
        ):
            ok, message = activity_boss.claim_boss_rewards(
                "u", operation_id="activity:boss-claim:u:message-1"
            )

        self.assertTrue(ok)
        self.assertEqual("进度奖励\n排行奖励", message)
        milestone.assert_called_once_with("u", "", "activity:boss-claim:u:message-1:milestone")
        rank.assert_called_once_with("u", "", "activity:boss-claim:u:message-1:rank")

    def test_targeted_claim_uses_matching_stable_child_operation_id(self):
        from nonebot_plugin_xiuxian_2.features.activity import activity_boss

        with patch.object(activity_boss, "claim_boss_rank_reward", return_value=(True, "排行奖励")) as rank:
            self.assertEqual(
                (True, "排行奖励"),
                activity_boss.claim_boss_rewards(
                    "u", "排行", "activity:boss-claim:u:message-2"
                ),
            )
        rank.assert_called_once_with("u", "", "activity:boss-claim:u:message-2:rank")


    def test_empty_configuration_is_a_rejection_not_an_exception(self):
        self.assertEqual("already_claimed", self.application.claim("u", "a", [], 100).status)
        self.assertEqual("not_unlocked", self.application.claim("u", "missing", [], 100).status)


if __name__ == "__main__": unittest.main()
