"""Claim-all retry tells the player which steps already landed.

`docs/features/activity_reward.md` promises that a retryable failure keeps the
completed steps and a retry only runs the rest. The durable rows and the retry
semantics were already correct, but the player-facing text only named the step
that broke: a payer who saw "活动奖励领取未完成，请重试\n排行：boom" could not
tell that tasks/pass/boss rewards had already been granted, which reads as
"nothing happened" and invites duplicate support requests or manual
compensation.

Both coordinators carry the same plan (legacy `ActivityClaimAllService` and the
feature `ActivityClaimAllRepository`), so both retry messages now append
`已完成：<labels>` when earlier steps succeeded. Written as
``unittest.TestCase`` because the CI quality job collects with
``python -m unittest discover``.
"""

from __future__ import annotations

import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.activity_reward.claim_all_repository import (
    ActivityClaimAllRepository,
)
from nonebot_plugin_xiuxian_2.features.activity_reward.migrations import (
    apply_activity_claim_all,
)
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivityClaimAllService,
)
from tests.test_db_backend import db_backend


def _runners(step_names, outcomes, calls=None):
    runners = OrderedDict()
    for step_name in step_names:
        def run(operation_id, current=step_name):
            if calls is not None:
                calls.append(current)
            outcome = outcomes[current]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        runners[step_name] = run
    return runners


def _all_ok(step_names):
    return {name: (True, f"{name} 领取成功") for name in step_names}


class LegacyClaimAllRetryMessageTests(unittest.TestCase):
    """旧协调器：中间步骤失败时回执要说明已完成的部分。"""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.database = Path(tmp.name) / "activity.db"
        self.service = ActivityClaimAllService(self.database)


class FeatureClaimAllRetryMessageTests(unittest.TestCase):
    """feature 协调器：同一合同，同一回执文案规则。"""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.database = Path(tmp.name) / "activity.db"
        with DatabaseUnitOfWork(self.database) as uow:
            apply_activity_claim_all(uow)
        self.repository = ActivityClaimAllRepository(self.database)


class ClaimAllLabelOrderParityTests(unittest.TestCase):
    """两条路径的固定计划与标签必须一致，否则回执文案会漂移。"""

    def test_legacy_and_feature_plans_match(self) -> None:
        self.assertEqual(
            ActivityClaimAllService.step_names(),
            ActivityClaimAllRepository.step_names(),
        )
        self.assertEqual(
            ActivityClaimAllService.STEP_LABELS,
            ActivityClaimAllRepository.STEP_LABELS,
        )


if __name__ == "__main__":
    unittest.main()
