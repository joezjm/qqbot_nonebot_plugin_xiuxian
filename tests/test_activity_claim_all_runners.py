"""Claim-all runner wiring: the production map must cover stage and rank rewards.

Written as ``unittest.TestCase`` because the CI quality job collects tests with
``python -m unittest discover``.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_activity_claim_steps import (
    build_legacy_activity_claim_runners,
)
from nonebot_plugin_xiuxian_2.features.activity_reward.claim_all_repository import (
    ActivityClaimAllRepository,
)
from nonebot_plugin_xiuxian_2.features.activity.transaction_service import (
    ActivityClaimAllService,
)


class ActivityClaimAllRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Path(self.tmp.name) / "activity.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_production_runner_map_matches_both_step_plans(self):
        runners = build_legacy_activity_claim_runners("u")

        self.assertEqual(ActivityClaimAllService.step_names(), tuple(runners))
        self.assertEqual(ActivityClaimAllRepository.step_names(), tuple(runners))
        self.assertEqual(
            ("tasks", "pass", "boss_milestone", "boss_rank", "stage", "rank"),
            tuple(runners),
        )
        self.assertTrue(callable(runners["stage"]))
        self.assertTrue(callable(runners["rank"]))


if __name__ == "__main__":
    unittest.main()
