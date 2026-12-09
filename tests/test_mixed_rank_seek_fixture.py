from pathlib import Path
import tempfile
import unittest

from tests import mixed_rank_seek_fixture as fixture
from tests.test_mixed_read_strata_fixture import manifest


class RankSeekFixtureTests(unittest.TestCase):
    def test_plan_covers_cohorts_and_writes_with_unique_messages(self):
        saved = manifest()
        readers = saved["groups"]["exact_blob"]
        saved["cohorts"] = {"near": readers[:8], "mid": readers[8:16], "deep": readers[16:]}
        numbers = set()
        self.assertEqual(416, sum(row["requests"] for row in fixture.phase_specs()))
        for index, spec in enumerate(fixture.phase_specs()):
            plan = fixture.request_plan(saved, spec["mode"], spec["requests"], index)
            self.assertEqual(plan, fixture.request_plan(saved, spec["mode"], spec["requests"], index))
            self.assertFalse(numbers.intersection(row["number"] for row in plan))
            numbers.update(row["number"] for row in plan)
            profiles = [row for row in plan if row["key"] == "profile_info"]
            self.assertEqual([48, 64, 32][index], len(profiles))
            self.assertEqual({"near", "mid", "deep"}, {row["rank_cohort"] for row in profiles})
            writes = [row for row in plan if row["key"] == "stone_training"]
            self.assertEqual([0, 64, 64][index], len(writes))
            self.assertTrue(all(row["actor"] in saved["groups"]["training_low"] for row in writes))
            if spec["mode"] == "contention":
                self.assertEqual(1, len({row["actor"] for row in writes}))
            for row in profiles:
                self.assertEqual(saved["expected_ranks"][row["actor"]], row["expected_ranks"])
        with self.assertRaises(ValueError):
            fixture.request_plan(saved, "pure", 192, 0)

