"""Validity checks must survive the zone-aware system clock.

``parse_duration`` writes validity times as naive strings (UTC instants without
their zone) while ``runtime_clock.now()`` is zone-aware.  Comparing the two
raises ``TypeError``, which made every redeem code or gift with a finite validity
crash when a player claimed it.  Only permanent ones ("无限"/"0") worked.
"""

import unittest
from datetime import datetime, timedelta, timezone

from nonebot_plugin_xiuxian_2.infrastructure.clock import SystemClock
from nonebot_plugin_xiuxian_2.features.compensation.presentation import common


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d %H:%M:%S")


class ValidityZoneTests(unittest.TestCase):
    def setUp(self) -> None:
        import nonebot_plugin_xiuxian_2.features.compensation.presentation.common as module

        self.previous = module.runtime_clock
        module.runtime_clock = SystemClock()
        self.addCleanup(setattr, module, "runtime_clock", self.previous)

    def test_finite_validity_no_longer_crashes(self) -> None:
        now = datetime.now(timezone.utc)
        future, past = now + timedelta(hours=1), now - timedelta(hours=1)
        self.assertFalse(common.is_expired({"expire_time": _stamp(future)}))
        self.assertTrue(common.is_expired({"expire_time": _stamp(past)}))
        self.assertTrue(common.is_not_started({"start_time": _stamp(future)}))
        self.assertFalse(common.is_not_started({"start_time": _stamp(past)}))

    def test_zone_aware_values_compare_as_utc(self) -> None:
        now = datetime.now(timezone.utc)
        self.assertFalse(common.is_expired({"expire_time": now + timedelta(minutes=5)}))
        local_naive = datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)
        # The same instant read as naive would look eight hours ahead; treated as UTC it is past.
        self.assertTrue(common.is_expired({"expire_time": local_naive - timedelta(hours=9)}))

    def test_permanent_and_unbounded_still_pass(self) -> None:
        self.assertFalse(common.is_expired({"expire_time": "无限"}))
        self.assertFalse(common.is_expired({}))
        self.assertFalse(common.is_not_started({}))


if __name__ == "__main__":
    unittest.main()
