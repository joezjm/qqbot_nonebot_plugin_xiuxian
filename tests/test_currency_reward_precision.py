from __future__ import annotations

from tests import mysql_client
import unittest

from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.core.numeric import as_int_like, bind_sqlite_param
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from tests import test_sign_in_service as sign_fixture
from tests import test_xianshi_plan_listing_feature as plan_fixture
from tests import test_arena_season_reward_service as arena_fixture


class SignRewardPrecisionTests(unittest.TestCase):
    setUp = sign_fixture.SignInApplicationTests.setUp
    tearDown = sign_fixture.SignInApplicationTests.tearDown


class PlanListingPrecisionTests(unittest.TestCase):
    setUp = plan_fixture.XianshiPlanListingFeatureTests.setUp
    tearDown = plan_fixture.XianshiPlanListingFeatureTests.tearDown
    list_plan = plan_fixture.XianshiPlanListingFeatureTests.list_plan
    scalar = plan_fixture.XianshiPlanListingFeatureTests.scalar


class ArenaRewardPrecisionTests(unittest.TestCase):
    setUp = arena_fixture.ArenaSeasonRewardServiceTests.setUp
    tearDown = arena_fixture.ArenaSeasonRewardServiceTests.tearDown
    claim = arena_fixture.ArenaSeasonRewardServiceTests.claim
    reset = arena_fixture.ArenaSeasonRewardServiceTests.reset


class SqlNumericRejectionTests(unittest.TestCase):
    def test_bank_interest_does_not_round_large_principal(self):
        from datetime import datetime
        from nonebot_plugin_xiuxian_2.features.bank.interest_rules import calculate_interest
        for value in (2**53 + 1, 2**63 + 1, 10**45 + 123):
            with self.subTest(value=value):
                result, hours = calculate_interest(saved_stone=value, saved_at="2026-11-12T10:00:00", settled_at=datetime(2026, 11, 12, 11), rate=1.0)
                self.assertEqual(value, result)
                self.assertEqual(1.0, hours)


class SharingRewardPrecisionTests(unittest.TestCase):
    from tests.test_dufang_share_repository import DufangShareRepositoryTests as Fixture
    setUp = Fixture.setUp
    tearDown = Fixture.tearDown
    migrate = Fixture.migrate
    settle = Fixture.settle
    stones = Fixture.stones
    sharing_stats = Fixture.sharing_stats


if __name__ == "__main__":
    unittest.main()
